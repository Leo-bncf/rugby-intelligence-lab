# LinkedIn post (draft)

> Draft to edit and post myself. Best format: upload `data/linkedin/rugby_intelligence_lab_carousel.pdf` as a
> document (a 6-slide carousel; made by `scripts/make_linkedin_slides.py`). Alternative: the video
> `data/video/live/live_view_h264.mp4`, or single images `data/linkedin/slide_1.png` ... `slide_6.png`.

---

🏉 I built a rugby analytics project as a BSc Data Science student at Centrale Lyon & emlyon, to learn the whole chain from data to computer vision.

What it does:
📊 Statistics: 48 matches of the 2023 Rugby World Cup, checked with 1,744 automatic rugby rules before any analysis. One result surprised me: once team strength is taken into account, territory is not linked to winning at match level.
🔎 A small research assistant (RAG) that answers only from my own validated documents and cites its sources.
🎥 Computer vision: YOLO finds the players, K-means sorts them into teams by shirt colour, and a calibrated camera model (homography) places everyone on a 2D map of the pitch, in metres.
🧠 A look inside the neural network: what its layers "see" on a real rugby frame.
📋 Tactics from 35,000 match events: possessions, kick or keep, getting out of your own 22.

What I learned is mostly about limits: tracking players in rucks is hard, the ball is too small for a general model, and my GTX 1660 runs at ~6 images/s, not 30.

Built with the help of AI (Claude, by Anthropic) for code and writing. The method, checks and limits are all documented in the repo.

Code and explanations: [link to the GitHub repository]

Video: Italy v Georgia 2024, by Superchilum, Wikimedia Commons, CC BY-SA 4.0 (annotated version under the same licence).
Statistics: World Rugby / Opta.

#DataScience #Rugby #ComputerVision #MachineLearning #Python

---

## Version française (courte)

🏉 Projet perso d'analyse rugby (BSc Data Science, Centrale Lyon & emlyon) : statistiques de la Coupe du monde 2023
vérifiées par 1 744 règles automatiques, un petit assistant (RAG) qui répond uniquement à partir de mes documents
validés en citant ses sources, et de la vision par ordinateur : détection des joueurs (YOLO), équipes par couleur de
maillot (K-means) et carte 2D du terrain en mètres grâce à une homographie.

Réalisé avec l'aide de l'IA (Claude, Anthropic) pour le code et la rédaction ; méthode, vérifications et limites
documentées dans le repo : [lien GitHub]

Vidéo : Italie–Géorgie 2024, par Superchilum, Wikimedia Commons, CC BY-SA 4.0. Statistiques : World Rugby / Opta.
