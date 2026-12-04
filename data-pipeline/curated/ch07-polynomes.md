# Chapitre 7 · Les polynômes

Dossier original candidat pour la Phase 0. Les coefficients et les variables sont réels sauf indication contraire.

## Cours

Un polynôme est une somme finie de monômes aₖxᵏ où k est un entier naturel. Le degré d’un polynôme non nul est le plus grand exposant de coefficient non nul. Un polynôme constant non nul est de degré zéro. Le polynôme nul n’a pas de degré au sens utilisé ici. Pour comparer deux polynômes, développer, réduire, puis comparer tous les coefficients homologues. Les termes dominants d’une somme peuvent s’annuler. Le degré du produit de deux polynômes non nuls est la somme de leurs degrés.

La division de P par un polynôme D non nul donne P=DQ+R, avec R nul ou de degré strictement inférieur à celui de D. Pour le diviseur x−a, le reste est P(a), obtenu en évaluant l’identité en a. Ainsi a est une racine si et seulement si x−a divise P. Développer permet de vérifier une factorisation. Pour résoudre une équation où un produit vaut zéro, résoudre chaque facteur puis réunir les solutions.

Une valeur isolée de x permet de réfuter une identité lorsque les deux résultats diffèrent. Elle ne suffit pas en général à prouver l’identité. Pour des polynômes de degré au plus 2, trois valeurs distinctes identiques suffisent, car un polynôme non nul de degré au plus 2 ne peut pas avoir trois racines distinctes.

## Exercices et corrigés

### L07-01 · Définition · 3 points
Pour chacune des expressions x⁴−3x+2, 5 et x⁻¹+1, dire si elle définit un polynôme et donner son degré si elle en est un.

**Corrigé.** x⁴−3x+2 a des exposants naturels et son terme dominant est x⁴, donc son degré est 4. Le polynôme constant 5 est non nul, de degré 0. L’expression x⁻¹+1 n’est pas un polynôme car elle contient un exposant négatif et n’est pas définie en 0.  
**Barème.** Première expression (1); constante (1); justification du troisième cas (1).

### L07-02 · Réduire et comparer · 4 points
P(x)=(x−2)(x+3) et Q(x)=x²+x−6. Montrer s’ils sont égaux et calculer leur valeur en −1.

**Corrigé.** P=x²+3x−2x−6=x²+x−6=Q. En −1, la valeur commune est 1−1−6=−6.  
**Barème.** Développement (1); réduction (1); identité (1); valeur (1).

### L07-03 · Annulation du terme dominant · 4 points
Pour a réel, déterminer le degré de P(x)=(a−2)x³+(a+1)x²−x+4 selon a.

**Corrigé.** Si a≠2, le coefficient de x³ est non nul, donc le degré est 3. Si a=2, ce coefficient est nul mais celui de x² vaut 3, donc le degré est 2.  
**Barème.** Coefficient dominant (1); premier cas (1); coefficient suivant dans le cas exceptionnel (1); degré exceptionnel (1).

### L07-04 · Coefficients inconnus · 4 points
Trouver a et b pour que (x+a)(x+b)=x²+5x+6, sachant que a≤b.

**Corrigé.** Le développement impose a+b=5 et ab=6. Alors (a−b)²=25−24=1 et a−b=−1 puisque a≤b. D’où a=2 et b=3, qui vérifient les deux conditions.  
**Barème.** Système par identification (1); différence (1); valeurs ordonnées (1); vérification (1).

### L07-05 · Reste sans division longue · 3 points
Trouver le reste de x³−2x+7 par x−2. Ce diviseur est-il un facteur ?

**Corrigé.** Le reste est P(2)=8−4+7=11. Il est non nul, donc x−2 n’est pas un facteur.  
**Barème.** Théorème du reste (1); calcul (1); conclusion (1).

### L07-06 · Division euclidienne · 4 points
Diviser x³+2x²−x+4 par x²+1. Donner quotient, reste et vérification.

**Corrigé.** Les premiers termes du quotient sont x puis 2. (x²+1)(x+2)=x³+2x²+x+2. En retranchant, le reste vaut −2x+2, de degré 1<2. En additionnant produit et reste, on retrouve le dividende.  
**Barème.** Quotient (1); reste (1); degré du reste (1); identité (1).

### L07-07 · Racine et facteur · 4 points
Pour quelle valeur de k le nombre 3 est-il racine de P(x)=x²+kx−6 ? Factoriser alors P.

**Corrigé.** P(3)=9+3k−6=3+3k. Il faut donc k=−1. P=x²−x−6=(x−3)(x+2), comme le confirme le développement.  
**Barème.** Condition de racine (1); k (1); facteurs (1); vérification (1).

### L07-08 · Produit nul et racines distinctes · 4 points
Résoudre (x−1)²(2x+6)=0 et préciser la multiplicité de chaque racine.

**Corrigé.** Le premier facteur s’annule uniquement en 1 et apparaît avec exposant 2. Le second est 2(x+3) et s’annule uniquement en −3. Les solutions sont {−3,1}, de multiplicités 1 et 2 respectivement.  
**Barème.** Produit nul (1); racine 1 (1); racine −3 (1); multiplicités (1).

### L07-09 · Identité réfutée · 3 points
Un élève affirme que (x−4)²=x²+16 pour tout x. Donner un contre-exemple et écrire l’identité correcte.

**Corrigé.** Pour x=4, le membre gauche vaut 0, le droit vaut 32. Le développement donne (x−4)²=x²−8x+16.  
**Barème.** Valeur de test (1); deux résultats et réfutation (1); développement correct (1).

### L07-10 · Interpolation · 4 points
Déterminer un polynôme P de degré 2 vérifiant P(0)=2, P(1)=4 et P(−1)=6.

**Corrigé.** Posons P=ax²+bx+c. P(0)=2 impose c=2. Les autres valeurs donnent a+b=2 et a−b=4. En additionnant, a=3, puis b=−1. Le coefficient dominant est non nul et P=3x²−x+2 vérifie les données.  
**Barème.** Modèle et c (1); système (1); a et b (1); vérification (1).

