# Chapitre 13 · Le produit scalaire

Dossier original candidat. Les calculs en coordonnées utilisent un repère orthonormé.

## Cours

Pour deux vecteurs non nuls u et v, u·v=‖u‖‖v‖cos θ, où θ∈[0,π] est l’angle entre eux. Avec un vecteur nul, le produit vaut 0. Dans un repère orthonormé, pour u=(a,b) et v=(c,d), on obtient ac+bd. Le produit scalaire est symétrique et distribue sur les sommes. En particulier u·u=‖u‖² et ‖u+v‖²=‖u‖²+2u·v+‖v‖². Pour deux vecteurs non nuls, un produit nul caractérise la perpendicularité, et son signe distingue angle aigu et obtus. La projection orthogonale sur une direction unitaire e donne la composante u·e. Dans un triangle ABC, en développant ‖AC−AB‖², on obtient BC²=AB²+AC²−2AB×AC cos Â.

## Exercices et corrigés

### P13-01 · Coordonnées · 3 points
Calculer u·v pour u=(2,−3), v=(4,5).

**Corrigé.** u·v=2×4+(−3)×5=8−15=−7.  
**Barème.** Formule (1); produits (1); résultat (1).

### P13-02 · Perpendicularité · 3 points
Vérifier que (3,2) et (2,−3) sont perpendiculaires.

**Corrigé.** Le produit vaut 6−6=0. Les deux vecteurs sont non nuls, donc ils sont perpendiculaires.  
**Barème.** Calcul (1); non-nullité (1); critère et conclusion (1).

### P13-03 · Paramètre · 3 points
Trouver t tel que (t,4) soit perpendiculaire à (2,−3).

**Corrigé.** Il faut 2t−12=0, donc t=6. Les deux vecteurs restent non nuls et le produit est alors nul.  
**Barème.** Équation (1); valeur (1); vérification (1).

### P13-04 · Norme · 3 points
Calculer la norme de u=(−5,12) en utilisant u·u.

**Corrigé.** u·u=25+144=169, donc ‖u‖=√169=13.  
**Barème.** Relation (1); carré (1); racine non négative (1).

### P13-05 · Angle exact · 4 points
u=(1,0), v=(1,√3). Trouver l’angle entre eux.

**Corrigé.** u·v=1; les normes valent 1 et 2. Donc cos θ=1/2, soit θ=π/3 dans [0,π].  
**Barème.** Produit (1); normes (1); cosinus (1); angle (1).

### P13-06 · Angle au sommet d’un triangle · 4 points
A=(0,0), B=(2,1), C=(−1,1). L’angle BAC est-il aigu, droit ou obtus ?

**Corrigé.** AB=(2,1), AC=(−1,1). Leur produit vaut −2+1=−1. Les vecteurs étant non nuls, le cosinus est négatif et l’angle est obtus.  
**Barème.** Vecteurs (1); produit (1); signe du cosinus (1); type d’angle (1).

### P13-07 · Norme d’une somme · 4 points
On donne ‖u‖=3, ‖v‖=4 et u·v=−2. Trouver ‖u+v‖.

**Corrigé.** Le carré vaut 9+2(−2)+16=21, donc la norme vaut √21.  
**Barème.** Identité (1); carrés (1); terme croisé et somme (1); norme (1).

### P13-08 · Projection signée · 4 points
Trouver la composante signée de u=(−2,5) dans la direction unitaire e=(1,0), puis le vecteur projeté.

**Corrigé.** u·e=−2. Le vecteur projeté vaut (u·e)e=(−2,0), dirigé à l’opposé de e.  
**Barème.** Produit (1); composante (1); vecteur (1); sens (1).

### P13-09 · Relation dans un triangle · 4 points
AB=5, AC=7 et Â=π/3. Calculer BC.

**Corrigé.** BC²=25+49−2×5×7×(1/2)=39, donc BC=√39.  
**Barème.** Relation (1); cosinus (1); calcul de BC² (1); longueur (1).

### P13-10 · Droite perpendiculaire · 4 points
À quelle condition sur y le point M=(3,y) appartient-il à la droite passant par A=(1,2) et perpendiculaire à u=(4,−2) ?

**Corrigé.** AM=(2,y−2). Le produit AM·u vaut 8−2(y−2). Il doit être nul, d’où y=6, qui vérifie le critère.  
**Barème.** AM (1); produit (1); valeur (1); vérification (1).
