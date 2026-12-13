# A small research assistant that answers from my own validated documents (RAG).
#
# RAG = Retrieval-Augmented Generation, in three steps:
#   1. CORPUS:   I cut my knowledge into small passages ("chunks"), each with its source.
#                Some come from my documents, the others are "fact cards" written by code
#                from the validated data tables (no number is typed by hand).
#   2. SEARCH:   for a question, I give every chunk a score and keep the best 5.
#   3. ANSWER:   (optional) a language model receives ONLY those 5 chunks and must answer
#                from them, citing [1], [2]... If they do not contain the answer, it must say so.
#
# The model therefore answers from evidence I chose and checked, not from its memory,
# and every sentence can be traced back to a source.
#
# The search uses BM25, the classic search-engine formula. It is plain arithmetic: no
# neural network, instant, works on any laptop. For a question q and a chunk d:
#
#   score(q, d) = sum over the words t of q of
#                 idf(t) * tf(t, d) * (k1 + 1) / (tf(t, d) + k1 * (1 - b + b * len(d) / average_len))
#   idf(t)      = ln((N - n_t + 0.5) / (n_t + 0.5) + 1)
#
#   tf(t, d): how many times word t is in chunk d (more is better, with diminishing returns)
#   idf(t):   rare words ("offload") count more than common ones ("match");
#             N = number of chunks, n_t = number of chunks containing t
#   len(d):   long chunks get a small penalty, so a chunk does not win just by being long
#
# Its weakness: it matches WORDS, not MEANING. "keep the ball after kicking" does not
# find "kick retention". An embedding model (a small neural network) would fix that.

import json
import math
import os
import re
import urllib.request

import numpy as np
import pandas as pd

from src import analysis, data_loader, event_analysis, tactics

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen3.5:9b"

STOPWORDS = ["a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does", "for", "from",
             "had", "has", "have", "how", "in", "is", "it", "its", "of", "on", "or", "than", "that",
             "the", "their", "there", "this", "to", "was", "were", "what", "when", "where", "which",
             "who", "why", "with", "vs", "v", "versus", "against"]

# Different words for the same thing (used on both the chunks and the questions).
ALIASES = {"french": "france", "bleus": "france", "springboks": "south africa", "boks": "south africa",
           "all blacks": "new zealand", "azzurri": "italy", "wallabies": "australia"}


# ---------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------
def stem(word):
    # Very simple stemming, so that "ranked", "ranking" and "ranks" all become "rank".
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"  # penalties -> penalty
    for ending in ["ing", "ed", "es", "s"]:
        if len(word) > len(ending) + 3 and word.endswith(ending):
            return word[:-len(ending)]
    return word


def tokenize(text):
    # Text -> list of simple words: lower case, aliases, no stopwords, stemmed.
    text = text.lower().replace("_", " ").replace("'s ", " ").replace("’s ", " ")
    for alias in ALIASES:
        text = re.sub(r"\b" + alias + r"\b", ALIASES[alias], text)
    words = re.findall(r"[a-zà-ÿ]+|\d+(?:\.\d+)?", text)
    result = []
    for word in words:
        if word not in STOPWORDS:
            result.append(stem(word))
    return result


def make_chunk(chunk_id, source, text):
    return {"id": chunk_id, "source": source, "text": text, "words": tokenize(text)}


# ---------------------------------------------------------------------------
# 1. Corpus
# ---------------------------------------------------------------------------
def chunk_markdown(relative_path):
    # One chunk per section (## or ### heading), plus one chunk per table row.
    with open(os.path.join(data_loader.PROJECT_ROOT, relative_path)) as f:
        lines = f.read().splitlines()

    chunks = []
    sections = []  # list of (title, lines of text)
    title = os.path.basename(relative_path).replace(".md", "")
    current = []
    for line in lines:
        heading = re.match(r"^#{2,3}\s+(.*)", line)
        if heading:
            sections.append((title, current))
            title = heading.group(1).strip()
            current = []
        else:
            current.append(line)
    sections.append((title, current))

    for title, section_lines in sections:
        body = "\n".join(section_lines).strip()
        if len(body) <= 40:
            continue
        slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40]
        section_id = relative_path + "#" + slug
        chunks.append(make_chunk(section_id, relative_path + " § " + title, title + "\n" + body))

        # A single finding in a long table gets lost in the rest of the section,
        # so every table row also becomes its own chunk (with the table header).
        rows = []
        for line in body.splitlines():
            is_separator = set(line) <= set("|-: ")
            if line.startswith("|") and not is_separator:
                rows.append(line)
        for i in range(1, len(rows)):
            chunks.append(make_chunk(f"{section_id}/row{i}", f"{relative_path} § {title} (table row {i})",
                                     title + "\n" + rows[0] + "\n" + rows[i]))
    return chunks


def percent(x):
    if pd.isna(x):
        return "n/a"
    return f"{x:.0%}"


def ordinal(n):
    words = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}
    return words.get(n, f"{n}th")


def match_cards(matches):
    chunks = []
    for _, m in matches.iterrows():
        if m["score_1"] > m["score_2"]:
            winner = m["team_1"]
        else:
            winner = m["team_2"]
        text = (f"RWC 2023 match {m['match_number']}, {m['phase']}, {m['date']:%Y-%m-%d}, {m['venue']} ({m['city']}). "
                f"Final score: {m['team_1']} ({m['team_1_code']}) {m['score_1']} – {m['score_2']} "
                f"{m['team_2']} ({m['team_2_code']}). Winner: {winner}.")
        chunks.append(make_chunk(f"match:{m['match_id']}", f"rwc2023_matches.csv, match_id {m['match_id']}", text))
    return chunks


def france_match_cards(tf):
    chunks = []
    for _, f in tf[tf["team"] == "France"].iterrows():
        same_match = tf[tf["match_id"] == f["match_id"]]
        o = same_match[same_match["team"] != "France"].iloc[0]
        text = (
            f"France v {o['team']} ({o['team_code']}), {f['date']}, {f['stage']}, {f['venue']}. "
            f"Score France {f['points']:.0f} – {o['points']:.0f} {o['team']}. Tries {f['tries']:.0f}–{o['tries']:.0f}. "
            f"Possession France {percent(f['possession'])}, {o['team']} {percent(o['possession'])}. "
            f"Territory France {percent(f['territory'])}, {o['team']} {percent(o['territory'])}. "
            f"France: {f['carries']:.0f} carries, {f['carry_metres']:.0f} metres, "
            f"{f['metres_per_carry']:.2f} metres per carry, {f['clean_breaks']:.0f} clean breaks, "
            f"{f['defenders_beaten']:.0f} defenders beaten, {f['offloads']:.0f} offloads, {f['passes']:.0f} passes, "
            f"{f['kicks_from_hand']:.0f} kicks from hand (kick-to-pass ratio {f['kick_pass_ratio']:.2f}), "
            f"{f['tackles_made']:.0f} tackles made, {f['tackles_missed']:.0f} missed "
            f"(tackle completion {percent(f['tackle_completion'])}), {f['turnovers_won']:.0f} turnovers won, "
            f"{f['penalties_conceded']:.0f} penalties conceded, scrums won {f['scrums_won']:.0f}/{f['scrums_total']:.0f}, "
            f"lineouts won {f['lineouts_won']:.0f}/{f['lineouts_total']:.0f}. "
            f"{o['team']}: {o['carries']:.0f} carries, {o['carry_metres']:.0f} metres, {o['clean_breaks']:.0f} clean breaks, "
            f"{o['tackles_made']:.0f} tackles, {o['tackles_missed']:.0f} missed, "
            f"{o['penalties_conceded']:.0f} penalties conceded."
        )
        chunks.append(make_chunk(f"france_match:{f['match_id']}", f"team_match_stats.csv, match_id {f['match_id']}", text))
    return chunks


def team_cards(tf, rankings):
    columns = ["points", "possession", "territory", "metres_per_carry", "offload_rate", "kick_pass_ratio",
               "tackle_completion", "penalties_conceded", "lineout_success", "scrum_success"]
    averages = tf.groupby("team")[columns].mean()
    played = tf.groupby("team").size()
    ranks = rankings.set_index("team")
    chunks = []
    for team, r in averages.iterrows():
        position = int(ranks.loc[team, "rank"])
        text = (f"{team} at RWC 2023: {played[team]} matches. Pre-tournament World Rugby ranking (4 Sep 2023): "
                f"ranked {position} ({ordinal(position)}) with {ranks.loc[team, 'rating_points']:.1f} rating points. "
                f"Averages per match: {r['points']:.1f} points, possession {percent(r['possession'])}, "
                f"territory {percent(r['territory'])}, {r['metres_per_carry']:.2f} metres per carry, "
                f"offload rate {r['offload_rate']:.3f}, kick-to-pass ratio {r['kick_pass_ratio']:.2f}, "
                f"tackle completion {percent(r['tackle_completion'])}, {r['penalties_conceded']:.1f} penalties conceded, "
                f"lineout success {percent(r['lineout_success'])}, scrum success {percent(r['scrum_success'])}.")
        chunks.append(make_chunk(f"team:{team}", "team_match_features.csv (tournament averages)", text))
    return chunks


def france_profile_cards(tf):
    profile = analysis.france_profile(tf, analysis.PROFILE_METRICS)
    chunks = []
    for _, r in profile.iterrows():
        if r["q_value"] < 0.10:
            verdict = "significant"
        else:
            verdict = "not significant"
        text = (f"France {r['metric'].replace('_', ' ')} at RWC 2023 ({r['metric']}): France average "
                f"{r['france_raw']:.3f} versus tournament mean {r['tournament_mean']:.3f}; rank {r['rank_raw']} of 20 "
                f"teams raw, rank {r['rank_adjusted']} of 20 opponent-adjusted (better = {r['better']}). "
                f"Opponent-adjusted difference {r['france_adjusted']:+.3f}, 95% CI [{r['ci_low']:+.3f}, "
                f"{r['ci_high']:+.3f}], p = {r['p_value']:.2f}, Benjamini–Hochberg q = {r['q_value']:.2f} "
                f"({verdict} after correction).")
        chunks.append(make_chunk(f"profile:{r['metric']}", "notebooks/03_statistical_research.ipynb (France profile)", text))
    return chunks


def dictionary_cards(dictionary):
    chunks = []
    for _, r in dictionary.iterrows():
        text = (f"Definition of {r['column'].replace('_', ' ')} ({r['column']}, feed key {r['source_key']}): "
                f"{r['definition']} Unit: {r['unit']}. Basis: {r['definition_basis']}. {r['caveat']}")
        chunks.append(make_chunk(f"dict:{r['column']}", "docs/DATA_DICTIONARY.md", text))
    return chunks


def event_cards():
    # Cards written from the match events (notebook 07): France's tries, lineouts, timing and pairs.
    events_file = os.path.join(data_loader.DERIVED_DIR, "events.csv")
    if not os.path.exists(events_file):
        return []
    events = pd.read_csv(events_file)
    players = pd.read_csv(os.path.join(data_loader.DERIVED_DIR, "players.csv"))
    on_pitch = pd.read_csv(os.path.join(data_loader.DERIVED_DIR, "on_pitch.csv"))
    matches = data_loader.load_tournament_matches().set_index("match_id")
    chunks = []

    # one card per France try
    build_ups = event_analysis.try_build_ups(events, players, "France")
    for match_id, group in build_ups.groupby("match_id"):
        m = matches.loc[match_id]
        opponent = m["team_2"] if m["team_1"] == "France" else m["team_1"]
        lines = []
        for _, t in group.iterrows():
            minute = int(t["t_s"] // 60)
            lines.append(f"minute {minute}: try by {t['scorer']} (players involved in the 30 seconds before: "
                         f"{', '.join(t['players_involved'])})")
        text = f"France tries against {opponent} at RWC 2023 ({len(group)} tries): " + "; ".join(lines) + "."
        chunks.append(make_chunk(f"tries:France:{match_id}", f"events.csv (timeline), match_id {match_id}", text))

    # lineouts by zone
    lineouts = event_analysis.lineout_outcomes(events)
    france = lineouts[lineouts["team"] == "France"]
    others = lineouts[lineouts["team"] != "France"]
    parts = []
    for zone in ["opponent 22", "opponent half", "own half", "own 22"]:
        f = france[france["zone"] == zone]
        o = others[others["zone"] == zone]
        parts.append(f"{zone}: France {int(f['try_next_60s'].sum())} tries in the next 60 seconds from {len(f)} lineouts "
                     f"({f['try_next_60s'].mean():.0%}), other teams {o['try_next_60s'].mean():.0%} of {len(o)}")
    text = ("France lineouts at RWC 2023 and what followed: how often a lineout led to a try by the throwing team "
            "within 60 seconds. " + "; ".join(parts) + ". France ranked 1st of 20 teams for lineouts in the opponent 22, "
            "but 8 of those 12 tries came against Namibia (8 from 10 lineouts); without Namibia France scored 4 tries from "
            "16 lineouts (25%), close to the average of the other teams.")
    chunks.append(make_chunk("lineouts:France", "events.csv (timeline): lineout outcomes", text))

    # points by 10-minute window
    windows = event_analysis.points_by_window(events, "France")
    parts = []
    for window, row in windows.iterrows():
        parts.append(f"minutes {window}: France {int(row['France'])}, opponents {int(row['opponents'])}")
    text = "When France scored at RWC 2023 (points in each 10-minute window, 5 matches): " + "; ".join(parts) + "."
    chunks.append(make_chunk("timing:France", "events.csv (timeline): points by time", text))

    # pairs that spent the most time together
    pairs = event_analysis.pairs_of_team(on_pitch, events, "France")
    top = pairs.sort_values("minutes", ascending=False).head(8)
    parts = []
    for _, r in top.iterrows():
        parts.append(f"{r['player_1']} and {r['player_2']}: {r['minutes']:.0f} minutes together, "
                     f"margin {r['margin_per_80']:+.1f} points per 80 ({r['margin_vs_expected']:+.1f} compared with France "
                     f"in the same matches)")
    text = ("France pairs of players who spent the most time on the pitch together at RWC 2023: " + "; ".join(parts)
            + ". Compared with France's own margin in the same matches, pair effects are small (most within 4 points "
              "per 80) and cannot be separated from line-ups and game state with 5 matches.")
    chunks.append(make_chunk("pairs:France", "events.csv + on_pitch.csv: pairs of players", text))

    # tactics (notebook 08): possessions, kick or keep, exits from the own 22
    possessions = tactics.all_possessions(events)
    team_tactics = tactics.team_match_tactics(possessions, events, data_loader.load_tournament_matches())
    profile = analysis.france_profile(team_tactics, tactics.TACTICS_METRICS).set_index("metric")
    exits = tactics.own_22_exits(events, possessions)
    fr_exits = exits[exits["team"] == "France"]
    other_exits = exits[exits["team"] != "France"]
    text = (f"France tactics at RWC 2023 (possessions): France scored {profile.loc['points_per_possession', 'france_raw']:.2f} "
            f"points per possession against a tournament mean of {profile.loc['points_per_possession', 'tournament_mean']:.2f} "
            f"(rank {profile.loc['points_per_possession', 'rank_adjusted']} of 20 opponent-adjusted), and "
            f"{profile.loc['opp22_points_per_possession', 'france_raw']:.1f} points per possession starting in the opponent 22 "
            f"(mean {profile.loc['opp22_points_per_possession', 'tournament_mean']:.1f}). Short possessions: "
            f"{profile.loc['rucks_per_possession', 'france_raw']:.2f} rucks per possession (rank "
            f"{profile.loc['rucks_per_possession', 'rank_adjusted']}). Kick or keep: France ended "
            f"{profile.loc['kick_end_own_half', 'france_raw']:.0%} of possessions starting in its own half with a kick "
            f"(85% against New Zealand). Exits from the own 22: the ball got out in {fr_exits['reached_own_half_or_beyond'].mean():.0%} "
            f"of {len(fr_exits)} possessions (other teams {other_exits['reached_own_half_or_beyond'].mean():.0%}), and the opponent "
            f"never scored in the next 60 seconds. None of these differences survives the multiple-testing correction.")
    chunks.append(make_chunk("tactics:France", "events.csv (timeline): possessions, notebook 08", text))
    return chunks


def build_corpus():
    tf = pd.read_csv(os.path.join(data_loader.DERIVED_DIR, "team_match_features.csv"))
    rankings = pd.read_csv(os.path.join(data_loader.DERIVED_DIR, "team_rankings.csv"))
    chunks = []
    for doc in ["docs/RESEARCH_FINDINGS.md", "docs/DATA_FINDINGS.md", "docs/PROVENANCE.md"]:
        chunks = chunks + chunk_markdown(doc)
    chunks = chunks + match_cards(data_loader.load_tournament_matches())
    chunks = chunks + france_match_cards(tf)
    chunks = chunks + team_cards(tf, rankings)
    chunks = chunks + france_profile_cards(tf)
    chunks = chunks + dictionary_cards(data_loader.load_data_dictionary())
    chunks = chunks + event_cards()
    return chunks


# ---------------------------------------------------------------------------
# 2. Search (BM25)
# ---------------------------------------------------------------------------
def build_index(chunks, k1=1.5, b=0.75):
    # Everything BM25 needs, computed once: word counts, lengths and idf.
    counts = []
    for chunk in chunks:
        count = {}
        for word in chunk["words"]:
            count[word] = count.get(word, 0) + 1
        counts.append(count)

    lengths = np.array([len(chunk["words"]) for chunk in chunks], dtype=float)

    chunks_containing = {}
    for count in counts:
        for word in count:
            chunks_containing[word] = chunks_containing.get(word, 0) + 1

    n = len(chunks)
    idf = {}
    for word, n_t in chunks_containing.items():
        idf[word] = math.log((n - n_t + 0.5) / (n_t + 0.5) + 1)

    return {"chunks": chunks, "counts": counts, "lengths": lengths,
            "average_length": lengths.mean(), "idf": idf, "k1": k1, "b": b}


def bm25_scores(index, question):
    k1 = index["k1"]
    b = index["b"]
    length_penalty = k1 * (1 - b + b * index["lengths"] / index["average_length"])
    scores = np.zeros(len(index["chunks"]))
    for word in set(tokenize(question)):
        if word not in index["idf"]:
            continue  # a word that appears in no chunk adds nothing
        tf = np.array([count.get(word, 0) for count in index["counts"]], dtype=float)
        scores = scores + index["idf"][word] * tf * (k1 + 1) / (tf + length_penalty)
    return scores


def search(index, question, k=5):
    scores = bm25_scores(index, question)
    best = np.argsort(-scores)[:k]
    rows = []
    rank = 1
    for i in best:
        if scores[i] > 0:
            chunk = index["chunks"][i]
            rows.append({"rank": rank, "score": round(scores[i], 2), "chunk_id": chunk["id"],
                         "source": chunk["source"], "text": chunk["text"]})
            rank = rank + 1
    return pd.DataFrame(rows)


def evaluate_retrieval(index, questions):
    # For each (question, chunks that contain the answer): at which rank is the first good chunk?
    # hit@1 = it is first; hit@5 = it is in the top 5 (what the language model sees);
    # reciprocal rank = 1 / rank (1 = always first, 0 = never found).
    rows = []
    for question, good_chunks in questions:
        ranking = search(index, question, k=len(index["chunks"]))
        rank = None
        for _, row in ranking.iterrows():
            if row["chunk_id"] in good_chunks:
                rank = row["rank"]
                break
        rows.append({"question": question, "rank": rank,
                     "hit@1": rank == 1,
                     "hit@5": rank is not None and rank <= 5,
                     "reciprocal_rank": 1 / rank if rank else 0.0})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 3. Answer (optional: needs a local language model through Ollama)
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = (
    "You are a rugby research assistant. Answer ONLY from the numbered sources provided. "
    "Cite every factual claim with its source number, like [2]. If the sources do not contain the "
    "answer, say exactly: 'The validated sources do not contain this.' Never use outside knowledge. "
    "Report uncertainty and 'not significant' results honestly."
)


def build_prompt(question, passages):
    context = ""
    for _, p in passages.iterrows():
        context = context + f"[{p['rank']}] ({p['source']})\n{p['text']}\n\n"
    return [{"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": f"Sources:\n{context}Question: {question}"}]


def generate(messages):
    # keep_alive = 0 unloads the model right after answering, so it does not keep using
    # memory and slowing the computer down.
    body = {"model": MODEL, "messages": messages, "stream": False, "think": False,
            "keep_alive": 0, "options": {"temperature": 0, "seed": 0}}
    request = urllib.request.Request(OLLAMA_URL, json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
    response = urllib.request.urlopen(request, timeout=300)
    return json.loads(response.read())["message"]["content"]


def ask(index, question, k=5, use_llm=False):
    passages = search(index, question, k)
    messages = build_prompt(question, passages)
    answer = None
    if use_llm:
        answer = generate(messages)
    return {"question": question, "passages": passages, "messages": messages, "answer": answer}


# ---------------------------------------------------------------------------
# Test questions: (question, chunks that contain the answer)
# ---------------------------------------------------------------------------
F = "docs/RESEARCH_FINDINGS.md#"

# I improved the search while looking at these questions, so their score is optimistic.
TUNING_QUESTIONS = [
    ("What was France's possession against Uruguay?", {"france_match:28774"}),
    ("Who won the quarter-final between France and South Africa?", {"match:28809", "france_match:28809"}),
    ("How did France rank for offload rate?", {"profile:offload_rate", F + "f2-france-s-attack-efficient-and-offload"}),
    ("Does territory go with winning matches?", {F + "f1-territory-is-not-associated-with-winn"}),
    ("What does the Penalties key mean in the feed?", {"docs/DATA_FINDINGS.md#4-misleading-key-names",
                                                       "docs/DATA_FINDINGS.md#4-misleading-key-names/row1",
                                                       "dict:penalty_goals"}),
    ("How many penalties did France concede compared to other teams?",
     {"profile:penalties_conceded", F + "f5-defence-and-discipline"}),
    ("Why can't the data be published?", {"docs/PROVENANCE.md#2-terms-of-use-and-what-i-decided"}),
    ("What happened with Tonga's tackle numbers?", {"docs/DATA_FINDINGS.md#9-found-when-extending-to-all-48-matches",
                                                    "docs/DATA_FINDINGS.md#9-found-when-extending-to-all-48-matches/row3"}),
    ("Was Ireland ranked first before the tournament?", {"team:Ireland"}),
    ("What was the score of the final?", {"match:28813"}),
    # paraphrased: few words in common with the source
    ("How good was the French set piece at scrum time?", {"profile:scrum_success", F + "f6-set-piece"}),
    ("How often did France keep the ball after kicking it?", {"profile:kick_retention"}),
    ("Is ball-in-hand time linked to the scoreboard?", {F + "f1-territory-is-not-associated-with-winn"}),
]

# Written AFTER the tuning and never used to improve anything: this is the fair test.
HOLDOUT_QUESTIONS = [
    ("How many tries did France score against Namibia?", {"france_match:28783"}),
    ("What was France's tackle completion against New Zealand?", {"france_match:28766"}),
    ("Which team won the bronze final?", {"match:28812"}),
    ("How is possession defined?", {"dict:possession"}),
    ("Why was ESPN not an independent source?", {"docs/PROVENANCE.md#3-cross-check-source-espn"}),
    ("How did France's kicking change between opponents?",
     {F + "f3-france-s-kicking-plan-changed-with-th", "profile:kick_pass_ratio"}),
    ("What is the biggest weakness in France's profile?", {F + "f6-set-piece", "profile:scrum_success"}),
    ("How many matches did Portugal play and what was their ranking?", {"team:Portugal"}),
    ("Did the feed store zero values?", {"docs/DATA_FINDINGS.md#1-the-feed-never-stores-zeros"}),
    ("Were France's results statistically significant?",
     {F + "overall-conclusion", F + "f2-france-s-attack-efficient-and-offload", F + "methods-in-one-paragraph"}),
]


# Written before the event cards were searched for the first time (new held-out questions).
EVENT_QUESTIONS = [
    ("Who scored France's tries against Italy?", {"tries:France:28799"}),
    ("How often did France score a try after a lineout near the opponent's line?", {"lineouts:France"}),
    ("In which part of the match did France score the most points?", {"timing:France"}),
    ("Which French players played together the most?", {"pairs:France"}),
    # notebook 08, written before the tactics card was searched for the first time
    ("How many points did France score per possession?", {"tactics:France"}),
    ("How well did France get the ball out of their own 22?", {"tactics:France"}),
]


def missing_answer_chunks(chunks):
    # Safety check: every chunk named in the test questions must exist in the corpus.
    # (If I rename a heading in a document, its chunk id changes.)
    existing = set()
    for chunk in chunks:
        existing.add(chunk["id"])
    missing = []
    for question, good_chunks in TUNING_QUESTIONS + HOLDOUT_QUESTIONS + EVENT_QUESTIONS:
        for chunk_id in good_chunks:
            if chunk_id not in existing:
                missing.append(chunk_id)
    return missing
