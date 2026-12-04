# Chapitre 8 · Équations, inéquations et systèmes

Dossier original candidat pour la Phase 0. Les solutions sont cherchées dans ℝ, sauf indication contraire.

## Cours

Résoudre une équation consiste à déterminer toutes les valeurs admissibles qui la rendent vraie. Avant tout calcul avec une fraction, exclure les zéros du dénominateur. Ajouter ou retrancher une même expression aux deux membres conserve l’équivalence. Multiplier ou diviser les deux membres par un réel non nul conserve une égalité. Pour une inégalité, l’ordre est inversé si ce réel est négatif. Si le signe du multiplicateur est inconnu, étudier les cas ou employer un tableau de signes.

Un produit est nul si et seulement si un facteur est nul. Pour une inéquation produit ou quotient, placer les zéros et les valeurs interdites sur une droite, déterminer le signe dans chaque intervalle et décider quels points frontières sont inclus. Pour a≥0, |x|≤a équivaut à −a≤x≤a; pour a<0, cette inégalité n’a pas de solution.

Un système exige que toutes les équations soient satisfaites simultanément. Par substitution, isoler une inconnue puis la remplacer dans l’autre équation. Par élimination, combiner les lignes pour faire disparaître une inconnue et conserver une seconde équation indépendante. Une contradiction donne un ensemble vide. Une identité obtenue après réduction peut indiquer une famille de solutions : préciser la relation qui subsiste.

## Exercices et corrigés

### E08-01 · Équation linéaire · 3 points
Résoudre 4(x−2)=2x+6.

**Corrigé.** En développant, 4x−8=2x+6, donc 2x=14 et x=7. La substitution donne 20 dans les deux membres.  
**Barème.** Développement (1); résolution (1); vérification (1).

### E08-02 · Paramètre et cas dégénérés · 4 points
Selon a∈ℝ, résoudre (a−2)x=a+1.

**Corrigé.** Si a≠2, l’unique solution est (a+1)/(a−2). Si a=2, l’équation devient 0=3, impossible.  
**Barème.** Distinction des cas (1); solution et unicité dans le premier cas (2); contradiction dans le second (1).

### E08-03 · Dénominateur interdit · 4 points
Résoudre (x²−4)/(x−2)=4.

**Corrigé.** Le domaine exclut 2. Pour x≠2, le quotient vaut x+2, car x²−4=(x−2)(x+2). L’équation réduite donne x=2, valeur exclue. L’ensemble des solutions est vide.  
**Barème.** Domaine (1); factorisation (1); solution de l’équation réduite (1); exclusion (1).

### E08-04 · Produit nul · 3 points
Résoudre (2x+1)(x−3)=0.

**Corrigé.** L’un ou l’autre facteur est nul. Le premier donne x=−1/2, le second x=3. Les deux sont solutions et le produit nul n’en admet pas d’autres.  
**Barème.** Critère (1); première racine (1); seconde racine et ensemble (1).

### E08-05 · Inversion du signe · 3 points
Résoudre 3−2x≤9.

**Corrigé.** On obtient −2x≤6. La division par −2 inverse l’ordre, donnant x≥−3. La borne est incluse.  
**Barème.** Isolation (1); inversion (1); intervalle ou inégalité équivalente (1).

### E08-06 · Signe d’un quotient · 4 points
Résoudre (x+1)/(x−2)≤0.

**Corrigé.** Les points critiques sont −1, racine du numérateur, et 2, interdit. Le quotient est positif sur ]−∞,−1[, négatif sur ]−1,2[, et positif sur ]2,+∞[. Il vaut 0 en −1. Donc les solutions forment [−1,2[.  
**Barème.** Points critiques (1); signes (1); inclusion de −1 (1); exclusion de 2 et ensemble (1).

### E08-07 · Valeur absolue · 3 points
Résoudre |2x−1|≤5.

**Corrigé.** On a −5≤2x−1≤5, donc −4≤2x≤6, puis −2≤x≤3.  
**Barème.** Double inégalité (1); translation (1); division et bornes (1).

### E08-08 · Élimination · 4 points
Résoudre le système x+2y=7 et 3x−2y=1.

**Corrigé.** L’addition donne 4x=8, donc x=2. La première équation impose y=5/2. La seconde vaut 6−5=1 et la première 2+5=7.  
**Barème.** Élimination (1); x (1); y (1); vérification (1).

### E08-09 · Dépendance et contradiction · 4 points
Pour k réel, décrire les solutions du système 2x−y=4 et 4x−2y=k.

**Corrigé.** Le membre gauche de la seconde équation est le double du premier. Si k≠8, les équations sont incompatibles. Si k=8, elles sont équivalentes et les solutions sont tous les couples (t,2t−4) pour t∈ℝ.  
**Barème.** Proportionnalité (1); condition sur k (1); cas incompatible (1); paramétrisation (1).

### E08-10 · Modélisation et intégralité · 4 points
On achète 11 cahiers à 6 ou 9 dirhams l’unité pour 81 dirhams. Combien de cahiers de chaque type ?

**Corrigé.** Pour x cahiers à 6 et y à 9, x+y=11 et 6x+9y=81. Soustraire 6(x+y)=66 de la seconde équation donne 3y=15; y=5 et x=6. Ces nombres sont naturels et le coût est 36+45=81.  
**Barème.** Définition et système (1); élimination (1); deux effectifs (1); contrôle (1).
