# Chapitre 4 · Projection dans le plan

Dossier original candidat pour la Phase 0. Les constructions sont décrites dans les énoncés.

## Cours

Pour projeter un point M sur une droite d suivant une direction non parallèle à d, tracer par M la droite de cette direction. Son unique intersection avec d est le projeté de M. Si M appartient déjà à d, il reste fixe. Pour une projection orthogonale, la direction est perpendiculaire à d. Quand la direction est parallèle à d, la construction générale ne définit aucun projeté unique.

Si deux points A et B ont pour projetés A′ et B′, la projection de [AB] est [A′B′], éventuellement réduit à un point. Pour A′≠B′, une projection parallèle conserve la proportion sur la droite : si M est sur [AB] avec AM/AB=t, alors A′M′/A′B′=t. Ceci se déduit du théorème de Thalès. Si A′=B′, tous les points de [AB] se projettent au même point. Une projection conserve donc le milieu, même dans le cas réduit.

Pour une projection orthogonale sur l’axe horizontal d’un repère orthonormé, (x,y) devient (x,0). Lorsqu’un triangle rectangle est projeté sur un côté par la perpendiculaire, les longueurs se calculent en identifiant d’abord les angles droits, puis avec Pythagore ou la similitude. Une projection parallèle oblique ne conserve généralement ni longueurs ni angles.

## Exercices et corrigés

### P04-01 · Projetés sur un axe · 3 points
Dans un repère orthonormé, projeter orthogonalement A=(−3,4) et B=(2,0) sur l’axe horizontal.

**Corrigé.** Les perpendiculaires sont verticales, l’abscisse est conservée et l’ordonnée devient 0. A′=(−3,0) et B′=B=(2,0).  
**Barème.** Direction (1); A′ (1); B′ (1).

### P04-02 · Projection horizontale · 3 points
Projeter M=(7,−2) sur la droite verticale x=3 parallèlement à l’axe horizontal.

**Corrigé.** La droite menée par M dans la direction imposée a pour équation y=−2. Elle coupe x=3 en M′=(3,−2).  
**Barème.** Direction (1); équation de la droite de projection (1); coordonnées (1).

### P04-03 · Projection oblique · 4 points
Dans un repère, projeter M=(2,6) sur l’axe horizontal parallèlement à la droite qui joint (0,0) et (1,2).

**Corrigé.** Un déplacement dans cette direction a la forme (t,2t). Il faut 6+2t=0, donc t=−3. L’abscisse obtenue est 2−3=−1 et M′=(−1,0).  
**Barème.** Direction (1); condition (1); paramètre (1); point (1).

### P04-04 · Direction impossible · 3 points
On veut projeter M=(1,2) sur y=0 dans une direction horizontale. La construction donne-t-elle un projeté ? Et pour N=(1,0) dans la même direction ?

**Corrigé.** La droite horizontale menée par M est y=2 et ne rencontre pas y=0. Celle menée par N est y=0 et tous ses points sont communs à la cible. Aucun projeté unique n’est défini dans ces deux cas.  
**Barème.** Cas M (1); cas N (1); conclusion sur l’unicité (1).

### P04-05 · Milieu · 4 points
A et B se projettent sur une droite d en A′ et B′ distincts, selon une même direction autorisée. I est le milieu de [AB]. Prouver que son projeté est le milieu de [A′B′].

**Corrigé.** Le rapport AI/AB vaut 1/2. Par conservation des rapports sur le segment dans une projection parallèle, A′I′/A′B′=1/2 et I′∈[A′B′]. C’est donc le milieu.  
**Barème.** Premier rapport (1); théorème applicable (1); transfert du rapport (1); conclusion (1).

### P04-06 · Image réduite · 3 points
Dans un repère orthonormé, quelle est l’image de [AB] avec A=(3,−2), B=(3,5) par projection orthogonale sur l’axe horizontal ? Justifier pour tous les points du segment.

**Corrigé.** Chaque point de [AB] a pour abscisse 3. Son projeté est donc (3,0), quel que soit son ordonnée. L’image est le singleton {(3,0)}.  
**Barème.** Abscisse constante (1); projeté commun (1); description de l’image (1).

### P04-07 · Rapport et distance · 4 points
Sur [AB], M vérifie AM=3 cm et AB=12 cm. A et B se projettent en A′ et B′ sur une droite avec A′B′=8 cm. Calculer A′M′ et M′B′.

**Corrigé.** AM/AB=1/4. Donc A′M′=8/4=2 cm. Comme M′ est entre A′ et B′, M′B′=8−2=6 cm.  
**Barème.** Rapport initial (1); conservation (1); distance A′M′ (1); distance M′B′ (1).

### P04-08 · Projection et distance minimale · 4 points
Dans un repère orthonormé, M=(2,5) et d est l’axe horizontal. Montrer que la distance de M à un point P quelconque de d est au moins 5, avec égalité pour un seul P.

**Corrigé.** Le projeté H=(2,0). Pour P≠H, MHP est rectangle en H et MP²=25+HP²>25. Pour P=H, MP=5. Donc H est l’unique point le plus proche.  
**Barème.** Projeté (1); Pythagore (1); inégalité stricte hors de H (1); minimum unique (1).

### P04-09 · Pied d’une hauteur · 4 points
ABC est rectangle en A, AB=6 cm et AC=8 cm. H est le projeté orthogonal de A sur (BC). Calculer AH en utilisant deux expressions de l’aire de ABC.

**Corrigé.** Pythagore donne BC=10 cm. L’aire vaut (6×8)/2=24 cm² et aussi BC×AH/2=5AH. Donc AH=24/5=4,8 cm.  
**Barème.** BC (1); aire par les côtés perpendiculaires (1); aire par la hauteur (1); AH (1).

### P04-10 · Deux directions de projection · 4 points
On projette M=(4,3) sur y=0. Comparer le projeté H obtenu orthogonalement dans un repère orthonormé et le projeté K obtenu suivant la direction (1,1). Calculer HK.

**Corrigé.** H=(4,0). Pour K, le déplacement (t,t) doit satisfaire 3+t=0, donc t=−3 et K=(1,0). Les points diffèrent et HK=3 unités.  
**Barème.** H (1); équation du paramètre (1); K (1); distance (1).

### P04-11 · Reconstituer le point · 4 points
M appartient à la droite y=4. Son projeté sur l'axe horizontal suivant la direction (2,−1) est H=(9,0). Retrouver M.

**Corrigé.** De M à H, l'ordonnée diminue de 4. Le déplacement est donc 4(2,−1)=(8,−4). M=H−(8,−4)=(1,4). En vérification, ce déplacement mène bien à H.  
**Barème.** Variation d'ordonnée (1); déplacement (1); point M (1); vérification (1).

### P04-12 · Ordre préservé sur une droite · 4 points
A, B, C sont alignés dans cet ordre, AB=2 cm et AC=5 cm. Les projetés A′ et C′ sur une droite d, suivant une direction autorisée, sont distincts. Si B′C′=9 cm, calculer A′B′.

**Corrigé.** BC=3 cm. La projection place B′ entre A′ et C′ et conserve le rapport entre AB et BC. Donc A′B′/9=2/3 et A′B′=6 cm.  
**Barème.** BC (1); ordre des images (1); rapport (1); résultat (1).
