# LinkedIn post (draft)

> Draft to edit and post myself. All visuals are real captures of my Jupyter notebooks (in `data/linkedin/jupyter/`):
> * **Video:** `jupyter_screen_recording.mp4` (31 s): scrolling through notebook 06, from the calibration maths to the live view
>   playing with the 2D map, ending on what the neural network "sees".
> * **Screenshots:** `01_notebook_overview.jpg`, `02_calibration_code_and_chart.jpg`, `03_calibration_check.jpg`,
>   `04_live_view_and_map.jpg`, `05_inside_the_network.jpg`, `06_kmeans_by_hand.jpg`, `07_teams_by_shirt_colour.jpg`.
>
> LinkedIn takes either one video or several images in a post, not both: post the recording, and the screenshots in a second post
> (or the other way round). Everything shown comes from open-licence footage (CC BY-SA 4.0, credited) or my own code: no World
> Rugby statistics.

---

## English

I wanted to see if I could turn a rugby video into data. 🏉

So I built a small pipeline: a neural network (YOLO) finds the players, a K-means I wrote by hand sorts them into teams by shirt
colour, and a homography (a 3×3 matrix linking pixels to metres) puts everyone on a 2D map of the pitch, frame by frame.

The part I'm proudest of is not the video, it's what checking taught me:

→ I assumed the pitch was 70 m wide. The calibration said 65. The maths was right, my assumption wasn't.
→ My data showed France were the best team in the World Cup at scoring tries from lineouts near the line. Then I split it by
opponent: 8 of the 12 came against Namibia. Without that match, France were average.
→ "Player X and player Y score more together" turned out to be mostly "they played the same weak opponents".

Behind the video there's more: checked statistics and 35,000 match events from the 2023 World Cup, a tactics analysis (possessions,
kick or keep, getting out of your own 22), and a small assistant that only answers from my own documents and cites its sources.

What doesn't work yet: the ball is too small to detect, players lose their identity in rucks, and my GTX 1660 runs at 6 images per
second, not 30.

I'm a BSc Data Science student (Centrale Lyon × emlyon). I built this with the help of AI (Claude) for code and writing; the method,
the checks and the limits are all documented in the repo 👇
github.com/Leo-bncf/rugby-intelligence-lab

Video: Italy v Georgia 2024, by Superchilum (Wikimedia Commons, CC BY-SA 4.0), annotated version under the same licence.

#DataScience #ComputerVision #Rugby #MachineLearning #Python

---

## Français

J'ai voulu voir si je pouvais transformer une vidéo de rugby en données. 🏉

J'ai construit une petite chaîne : un réseau de neurones (YOLO) trouve les joueurs, un K-means codé à la main les répartit en équipes
selon la couleur du maillot, et une homographie (une matrice 3×3 qui relie les pixels aux mètres) place chaque joueur sur une carte
2D du terrain, image par image.

Ce dont je suis le plus fier, ce n'est pas la vidéo, c'est ce que les vérifications m'ont appris :

→ Je pensais que le terrain faisait 70 m de large. La calibration a dit 65. Les maths avaient raison, pas mon hypothèse.
→ Mes données disaient que la France était la meilleure équipe de la Coupe du monde pour marquer après une touche près de la ligne.
En séparant par adversaire : 8 essais sur 12 contre la Namibie. Sans ce match, la France est dans la moyenne.
→ « Les joueurs X et Y marquent plus ensemble » voulait surtout dire « ils ont joué les mêmes adversaires faibles ».

Derrière la vidéo : des statistiques vérifiées et 35 000 événements de match de la Coupe du monde 2023, une analyse tactique
(possessions, jouer au pied ou à la main, sortir de ses 22 m), et un petit assistant qui ne répond qu'à partir de mes propres
documents, en citant ses sources.

Ce qui ne marche pas encore : le ballon est trop petit pour être détecté, les joueurs perdent leur identité dans les rucks, et ma
GTX 1660 tourne à 6 images par seconde, pas 30.

Je suis en BSc Data Science (Centrale Lyon × emlyon). Projet réalisé avec l'aide de l'IA (Claude) pour le code et la rédaction ;
la méthode, les vérifications et les limites sont documentées dans le repo 👇
github.com/Leo-bncf/rugby-intelligence-lab

Vidéo : Italie–Géorgie 2024, par Superchilum (Wikimedia Commons, CC BY-SA 4.0), version annotée sous la même licence.

#DataScience #ComputerVision #Rugby #MachineLearning #Python
