# Chapitre 1 · Les ensembles de nombres ℕ, ℤ, ℚ, 𝔻 et ℝ

Dossier original candidat pour la Phase 0. On prend ℕ={0,1,2,…} et 𝔻 désigne les réels ayant une écriture décimale finie.

## Cours

Les entiers naturels sont dans ℕ, les entiers relatifs dans ℤ. Un décimal fini s’écrit a/10ⁿ avec a entier et n naturel. Un rationnel s’écrit a/b avec a et b entiers et b non nul. Les inclusions sont ℕ⊂ℤ⊂𝔻⊂ℚ⊂ℝ. Les inclusions sont strictes : par exemple −1, 1/2, 1/3 et √2 appartiennent respectivement aux différences successives. L’entier écrit 3,00 reste un entier.

Une fraction irréductible a une écriture décimale finie si et seulement si son dénominateur positif n’a que 2 et 5 comme facteurs premiers. En effet, il doit diviser une puissance de 10. Réciproquement, en complétant les facteurs 2 et 5, on obtient un dénominateur 10ⁿ. La distinction s’effectue après réduction.

Pour simplifier une puissance à exposant négatif, exiger une base non nulle. Pour un radical réel √a, exiger a≥0. Le radical désigne le nombre non négatif dont le carré vaut a, donc √(a²)=|a|. La notation scientifique d’un réel non nul est a×10ⁿ avec 1≤|a|<10 et n entier.

## Exercices et corrigés

### N01-01 · Classer des nombres · 4 points
Donner le plus petit des ensembles du cours contenant chacun de 0, −7, 0,125 et 2/3.

**Corrigé.** 0∈ℕ; −7∈ℤ mais pas ℕ; 0,125=125/1000 est décimal non entier; 2/3 est rationnel non décimal car le dénominateur irréductible est 3.  
**Barème.** Premier classement (1); deuxième nombre (1); troisième nombre (1); quatrième nombre (1).

### N01-02 · Réduire avant de classer · 3 points
La fraction 18/48 représente-t-elle un décimal fini ? Donner son écriture décimale.

**Corrigé.** 18/48=3/8. Le dénominateur 8=2³ permet d’écrire 3/8=375/1000=0,375.  
**Barème.** Réduction (1); justification par la puissance de 2 (1); écriture décimale (1).

### N01-03 · Fractions équivalentes · 3 points
Écrire −1,075 sous forme de fraction irréductible.

**Corrigé.** −1,075=−1075/1000. En divisant par 25, on obtient −43/40. Le nombre 43 n’a aucun facteur commun avec 40.  
**Barème.** Mise sur 1000 (1); simplification (1); irréductibilité (1).

### N01-04 · Exponentiation · 3 points
Calculer 2⁵×2⁻³ et classer le résultat dans le plus petit ensemble possible.

**Corrigé.** Même base non nulle, donc le produit est 2^(5−3)=2²=4. Le résultat appartient à ℕ.  
**Barème.** Loi des exposants (1); calcul (1); classement (1).

### N01-05 · Écriture scientifique · 3 points
Écrire 0,000072 en notation scientifique et vérifier l’égalité.

**Corrigé.** 0,000072=7,2×10⁻⁵. Le déplacement de cinq rangs vers la gauche redonne le nombre initial, et 1≤7,2<10.  
**Barème.** Mantisse (1); exposant (1); vérification (1).

### N01-06 · Radical et valeur absolue · 4 points
Calculer √((−9)²) et √(49/64). Donner le plus petit ensemble pour chaque résultat.

**Corrigé.** √((−9)²)=|−9|=9, dans ℕ. √(49/64)=7/8=0,875, décimal non entier.  
**Barème.** Premier calcul (1); premier classement (1); second calcul (1); second classement (1).

### N01-07 · Irrationalité · 4 points
En supposant √2=p/q avec p et q naturels strictement positifs et premiers entre eux, déduire une contradiction.

**Corrigé.** p²=2q², donc p² est pair et p aussi. Écrire p=2k donne q²=2k², donc q est également pair. Cela contredit l’irréductibilité.  
**Barème.** Équation (1); parité de p justifiée (1); parité de q justifiée (1); contradiction (1).

### N01-08 · Fermeture et contre-exemple · 3 points
La différence de deux naturels est-elle toujours naturelle ? Toujours entière ? Justifier.

**Corrigé.** Non pour ℕ : 2−5=−3. Oui pour ℤ : tout naturel est entier, et une différence d’entiers est entière.  
**Barème.** Réponse ℕ (1); contre-exemple (1); réponse ℤ justifiée (1).

### N01-09 · Décimal périodique · 4 points
Soit x=0,272727… avec répétition du bloc 27. Écrire x sous forme de fraction irréductible et dire si x est un décimal fini.

**Corrigé.** 100x=27,272727…, donc 99x=27 et x=27/99=3/11. Le dénominateur irréductible est 11, donc l’écriture décimale n’est pas finie.  
**Barème.** Décalage (1); soustraction (1); réduction (1); caractère non décimal (1).

### N01-10 · Domaine d’une expression · 4 points
Pour quels réels x l’expression √(x−2)/(x−3) est-elle définie ? Calculer sa valeur en 6.

**Corrigé.** Il faut x−2≥0 et x≠3. Le domaine est [2,3[∪]3,+∞[. En 6, l’expression vaut √4/3=2/3.  
**Barème.** Condition du radical (1); condition du dénominateur (1); domaine (1); valeur (1).

