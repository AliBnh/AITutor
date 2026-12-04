# Chapitre 14 · Géométrie dans l’espace

Dossier original de remédiation Phase 0. Les références de cadrage du chapitre sont les éléments Alloschool 99267 (cours), 58056 (résumé) et 98719 (positions relatives). Les énoncés et barèmes ci-dessous sont originaux. Dossier candidat, en attente d’intégration au pipeline de publication.

## Cours

Deux points distincts déterminent une droite. Trois points non alignés déterminent un plan. Un plan peut aussi être déterminé par une droite et un point extérieur, deux droites sécantes, ou deux droites strictement parallèles. Si deux points distincts d’une droite appartiennent à un plan, la droite entière appartient à ce plan.

Deux droites coplanaires sont confondues, sécantes ou strictement parallèles. Si elles ne sont pas coplanaires, elles sont gauches. Pour une droite et un plan, les trois possibilités sont l’inclusion, l’intersection en un point et le parallélisme strict. Deux plans sont confondus, strictement parallèles, ou se coupent selon une droite. Pour construire cette droite, chercher deux points communs distincts. Si les deux plans contiennent des droites parallèles et se coupent, leur droite d’intersection est parallèle à ces droites.

Une droite est perpendiculaire à un plan si elle est perpendiculaire à deux droites sécantes de ce plan passant par son pied. Dans un pavé droit, une arête est perpendiculaire au plan d’une face à laquelle elle est perpendiculaire aux deux arêtes incidentes. Pour une longueur oblique, identifier les triangles rectangles successifs avant d’appliquer Pythagore.

Une section plane est l’ensemble des points communs au solide et au plan. Une section parallèle à la base d’une pyramide, située entre le sommet et la base, est une réduction de la base. Le rapport des longueurs est le rapport des distances au sommet, mesurées perpendiculairement aux plans. L’aire est multipliée par le carré du rapport et le volume de la pyramide réduite par son cube. Pour un cylindre droit, une section parallèle aux bases est un disque de même rayon. Pour une sphère de rayon R, un plan à distance d du centre, avec 0 ≤ d < R, donne un cercle de rayon √(R²−d²). Le centre du cercle est le projeté orthogonal du centre de la sphère sur le plan.

Volumes usuels : pavé droit, produit des trois dimensions. Cylindre droit, aire de la base × hauteur. Pyramide et cône, un tiers de l’aire de la base × hauteur. Boule, 4πR³/3. Employer des longueurs dans une même unité avant tout calcul d’aire ou de volume.

## Exercices et corrigés

### G14-01 · Déterminer un plan · 3 points

A et B sont distincts; C n’est pas sur (AB). Un plan P contient (AB) et C. Un plan Q contient A, B et C. Montrer que P=Q.

**Corrigé.** P et Q contiennent A, B et C. C n’appartenant pas à (AB), ces trois points sont non alignés. Ils déterminent un plan unique, donc P=Q.

**Barème.** Appartenance des trois points aux deux plans (1); non-alignement (1); unicité et conclusion (1).

### G14-02 · Droites gauches · 3 points

Dans le pavé droit ABCDEFGH, ABCD et EFGH sont les faces opposées et AE, BF, CG, DH les arêtes correspondantes. Classer les droites (AB) et (CG), en justifiant.

**Corrigé.** (CG) rencontre le plan (ABC) uniquement en C, qui n’est pas sur (AB). Les droites ne se coupent donc pas. Elles ne sont pas parallèles : (CG) est perpendiculaire au plan (ABC), alors que (AB) y est contenue. Deux droites coplanaires disjointes seraient parallèles. Elles sont donc gauches.

**Barème.** Absence de point commun (1); directions non parallèles (1); conclusion avec critère de coplanarité (1).

### G14-03 · Intersection de plans · 3 points

A, B, C, D sont les sommets d’un tétraèdre non aplati. Déterminer l’intersection des plans (ABD) et (ACD).

**Corrigé.** Les deux plans contiennent A et D, donc (AD). Ils sont distincts, car sinon les quatre sommets seraient coplanaires. Leur intersection est donc (AD).

**Barème.** Points communs (1); distinction des plans (1); intersection (1).

### G14-04 · Droite et plan · 4 points

Dans un cube ABCDEFGH avec les arêtes verticales AE, BF, CG, DH, classer chacune des droites (EF), (CE) et (AB) par rapport au plan (ABC). Pour une droite sécante, donner le point d’intersection.

**Corrigé.** (EF) est dans la face supérieure, dont le plan est strictement parallèle à celui de la face inférieure. Elle est donc strictement parallèle au plan (ABC). (CE) contient C dans le plan et E hors du plan, donc le rencontre uniquement en C. (AB) est incluse car A et B sont deux points distincts du plan.

**Barème.** Parallélisme strict motivé (1); sécance motivée et point C (2); inclusion motivée (1).

### G14-05 · Théorème du toit · 4 points

P et Q sont deux plans distincts ayant S en commun. P contient une droite d, Q contient une droite e, et d et e sont strictement parallèles. Quelle droite faut-il tracer pour représenter P ∩ Q ? Justifier sans dessin.

**Corrigé.** Comme P et Q sont distincts et ont S en commun, leur intersection est une droite passant par S. Un plan contenant une droite contient la parallèle à cette droite menée par n’importe lequel de ses points. La parallèle à d menée par S appartient donc à P, et aussi à Q car d et e ont la même direction. C’est la droite d’intersection.

**Barème.** Plans sécants et point commun (1); parallèle dans P (1); parallèle dans Q (1); conclusion (1).

### G14-06 · Perpendicularité · 4 points

Dans le pavé droit ABCDEFGH, ABCD et EFGH sont les faces opposées et AE, BF, CG, DH les arêtes correspondantes. Prouver que (AE) est perpendiculaire au plan (ABC). Quelle est la projection orthogonale du point E sur ce plan ?

**Corrigé.** Les faces rectangles ABFE et ADHE donnent AE ⟂ AB et AE ⟂ AD. Les droites (AB) et (AD) sont sécantes en A dans le plan (ABC). Le critère de perpendicularité donne AE ⟂ (ABC). Comme A appartient au plan, le projeté est A.

**Barème.** angle droit entre AE et AB (1); angle droit entre AE et AD (1); application du critère (1); projeté (1).

### G14-07 · Diagonale d’un pavé · 4 points

Dans le pavé droit ABCDEFGH, ABCD et EFGH sont les faces opposées et AE, BF, CG, DH les arêtes correspondantes. On donne AB=3 cm, BC=4 cm et CG=12 cm. Calculer AG.

**Corrigé.** ABC est rectangle en B, donc AC²=3²+4²=25. CG est perpendiculaire au plan (ABC) et donc à AC, qui passe par C. ACG est rectangle en C, donc AG²=25+144=169 et AG=13 cm.

**Barème.** Première diagonale de face et calcul (1); justification de la perpendicularité pour le second triangle (1); deuxième relation de Pythagore (1); conclusion et unité (1).

### G14-08 · Section de pyramide · 4 points

Une pyramide a une base carrée de côté 9 cm et une hauteur de 12 cm. Un plan parallèle à la base coupe la pyramide à une distance de 4 cm du sommet, mesurée perpendiculairement au plan. Calculer l’aire de la section et le volume de la petite pyramide du côté du sommet.

**Corrigé.** Le rapport de réduction vaut 4/12=1/3. Le carré de section a pour côté 3 cm et pour aire 9 cm². La petite pyramide a pour hauteur 4 cm, donc pour volume 9×4/3=12 cm³.

**Barème.** Rapport (1); côté et aire (1); formule du volume (1); résultat et unité (1).

### G14-09 · Section d’une sphère · 4 points

Une sphère a pour centre O et rayon 10 cm. Un plan P est à 6 cm de O. Déterminer la nature et le rayon de la section et identifier son centre.

**Corrigé.** Le projeté orthogonal I de O sur P est à 6 cm de O. Pour tout point M de la section, le triangle OIM est rectangle en I et OM=10 cm. Ainsi IM²=100−36=64. Réciproquement, tout point de P à 8 cm de I est à 10 cm de O par Pythagore. La section est le cercle de centre I et de rayon 8 cm.

**Barème.** Identification du projeté (1); triangle et calcul (1); réciproque (1); nature et rayon (1).

### G14-10 · Capacité et unités · 4 points

Un récipient cylindrique droit de rayon intérieur 5 cm et de hauteur 18 cm est rempli. On verse tout son contenu dans un récipient conique droit de même rayon intérieur et de hauteur 48 cm, initialement vide. Déterminer si le cône déborde et, si oui, donner le volume qui déborde.

**Corrigé.** Le cylindre contient 25π×18=450π cm³. Le cône contient au maximum 25π×48/3=400π cm³. Puisque 450π>400π, il déborde de 50π cm³.

**Barème.** Volume du cylindre (1); capacité du cône avec le facteur 1/3 (1); comparaison (1); excédent avec unité (1).


### G14-11 · Section de pavé parallèle à une face · 4 points
Un pavé droit a une base de 8 cm sur 5 cm et une hauteur de 10 cm. Un plan parallèle à la base coupe les quatre arêtes verticales à 3 cm de hauteur. Décrire la section et calculer le volume situé au-dessous.

**Corrigé.** Chaque sommet de section est la translation du sommet de base correspondant de 3 cm dans la direction verticale. La section est donc un rectangle de dimensions 8 cm et 5 cm. La partie inférieure est un pavé de hauteur 3 cm, de volume 8×5×3=120 cm³.  
**Barème.** Translation des sommets (1); rectangle et dimensions (1); hauteur de la partie inférieure (1); volume (1).
