# Chapitre 2 · Arithmétique dans ℕ

Dossier original candidat pour la remédiation Phase 0. Chaque exercice est indépendant; chaque barème attribue les points par étape.

## Cours

Pour a et b naturels et a non nul, a divise b si b=a×k pour un entier naturel k. Dans la division euclidienne de n par d>0, il existe un unique couple (q,r) tel que n=dq+r et 0≤r<d. Le reste nul caractérise la divisibilité. Un entier est pair si son reste modulo 2 est nul. Une somme d’entiers impairs est paire si elle contient un nombre pair de termes, et impaire sinon. Les critères de divisibilité par 3 et 9 utilisent la somme des chiffres. Ceux par 2, 5 et 10 utilisent le dernier chiffre.

Un nombre premier est un entier supérieur à 1 qui a exactement deux diviseurs positifs. Pour décider si n>1 est premier, il suffit de tester les nombres premiers inférieurs ou égaux à √n. Tout entier supérieur à 1 se décompose en produit de nombres premiers, de manière unique à l’ordre près. Pour deux entiers positifs, le PGCD s’obtient en prenant les exposants minima de leurs facteurs premiers, avec un exposant nul pour un facteur absent. Le PPCM prend les exposants maxima. La division par le PGCD rend une fraction irréductible. Le PGCD indique aussi le nombre maximal de lots identiques sans reste. Le PPCM indique le premier retour simultané de deux événements périodiques ayant démarré ensemble.

## Exercices et corrigés

### A02-01 · Division euclidienne · 3 points
Diviser 413 par 17. Donner quotient et reste et expliquer pourquoi ce reste convient.

**Corrigé.** 17×24=408 et 413−408=5. Comme 0≤5<17, le quotient est 24 et le reste 5.  
**Barème.** Produit (1); reste (1); encadrement et conclusion (1).

### A02-02 · Reconstruire le dividende · 3 points
Le quotient de la division euclidienne de N par 13 est 8 et son reste est 11. Trouver N et déterminer si N est multiple de 13.

**Corrigé.** 11<13, donc la description est cohérente. N=13×8+11=115. Le reste est non nul, donc N n’est pas multiple de 13.  
**Barème.** Équation de division (1); résultat (1); critère de divisibilité (1).

### A02-03 · Critères de divisibilité · 4 points
Compléter le chiffre x dans 42x5 pour rendre le nombre divisible par 9. Est-il alors divisible par 2 ? Par 5 ?

**Corrigé.** La somme des chiffres est 11+x, entre 11 et 20. Le seul multiple de 9 dans cet intervalle est 18, donc x=7. Le dernier chiffre 5 rend le nombre divisible par 5 mais pas par 2.  
**Barème.** Somme (1); unique multiple et chiffre (1); décision pour 2 (1); décision pour 5 (1).

### A02-04 · Parité · 3 points
Pour tout naturel n, montrer que n(n+1) est pair. Expliquer pourquoi la conclusion reste vraie pour n=0.

**Corrigé.** Deux entiers consécutifs ont des parités opposées. L’un est donc multiple de 2, et le produit l’est aussi. Pour n=0 le produit vaut 0=2×0.  
**Barème.** Parités opposées (1); facteur pair et conclusion (1); cas nul (1).

### A02-05 · Test de primalité · 4 points
Décider si 97 est premier sans tester tous les entiers inférieurs à 97.

**Corrigé.** √97<10, donc tester 2, 3, 5 et 7 suffit. 97 est impair, sa somme des chiffres vaut 16, son dernier chiffre est 7 et 97=7×13+6. Aucun des quatre nombres ne le divise. Il est premier.  
**Barème.** Borne (1); liste complète (1); tests corrects (1); conclusion (1).

### A02-06 · Décomposition première · 3 points
Décomposer 540 en facteurs premiers et vérifier le résultat par multiplication.

**Corrigé.** 540=54×10=(2×3³)×(2×5)=2²×3³×5. Le produit 4×27×5 vaut 540.  
**Barème.** Décomposition intermédiaire (1); facteurs premiers et exposants (1); vérification (1).

### A02-07 · Simplification · 4 points
Rendre la fraction 84/126 irréductible en utilisant les facteurs premiers.

**Corrigé.** 84=2²×3×7 et 126=2×3²×7. Le PGCD est 2×3×7=42. Le quotient des deux divisions donne 2/3, irréductible car 2 et 3 sont premiers distincts.  
**Barème.** Décompositions (1); PGCD (1); quotient (1); irréductibilité (1).

### A02-08 · Lots identiques · 4 points
Répartir 96 jetons rouges et 72 bleus dans le plus grand nombre possible de lots identiques sans reste. Déterminer la composition d’un lot.

**Corrigé.** Le nombre de lots divise les deux stocks. Or 96=2⁵×3 et 72=2³×3², donc le PGCD est 24. Chaque lot contient 96/24=4 jetons rouges et 72/24=3 bleus.  
**Barème.** Modélisation en diviseur commun (1); décompositions (1); maximum (1); composition (1).

### A02-09 · Retours simultanés · 4 points
Deux signaux retentissent ensemble à 9 h. Le premier se répète toutes les 18 minutes, le second toutes les 24 minutes. À quelle heure retentissent-ils de nouveau ensemble pour la première fois ?

**Corrigé.** Les délais convenables sont les multiples communs positifs. 18=2×3² et 24=2³×3, donc le PPCM est 2³×3²=72 minutes. 9 h + 72 min = 10 h 12.  
**Barème.** Modélisation (1); décompositions (1); minimum commun (1); heure (1).

### A02-10 · Retrouver un entier · 4 points
Soit n un naturel tel que 40≤n≤80. Son reste dans la division par 7 est 3 et il est divisible par 5. Trouver tous les n possibles.

**Corrigé.** Les multiples de 5 dans l’intervalle sont 40,45,50,55,60,65,70,75,80. Leurs restes successifs modulo 7 sont 5,3,1,6,4,2,0,5,3. Les possibilités sont donc exactement 45 et 80.  
**Barème.** Liste exhaustive des multiples (1); méthode de vérification (1); 45 (1); 80 et absence d’autre solution (1).

### A02-11 · Même reste · 3 points
Quel est le plus petit entier supérieur à 50 qui a le même reste que 31 dans la division par 8 ?

**Corrigé.** 31=8×3+7. Les entiers de reste 7 sont de la forme 8k+7. Pour k=5 on obtient 47≤50 et pour k=6 on obtient 55>50. La suite étant croissante, 55 est le premier.  
**Barème.** Reste (1); forme générale (1); minimum (1).

### A02-12 · Multiples dans un intervalle · 4 points
Combien d'entiers de 100 à 200 inclus sont multiples de 6, mais pas de 9 ?

**Corrigé.** Les multiples de 6 vont de 102=6×17 à 198=6×33, soit 17 nombres. Ceux également divisibles par 9 sont les multiples de PPCM(6,9)=18 : de 108=18×6 à 198=18×11, soit 6 nombres. Il en reste 11.  
**Barème.** Bornes pour 6 (1); nombre de multiples de 6 (1); exclusion et comptage des multiples communs (1); résultat (1).

### A02-13 · Divisibilité d'une expression · 3 points
Montrer que 9 divise 10n−n pour tout naturel n. Est-ce encore vrai pour 10n+1 lorsque n=8 ?

**Corrigé.** 10n−n=9n, donc 9 divise la différence. Pour n=8, 10n+1=81=9×9, donc oui dans ce cas.  
**Barème.** Factorisation (1); conclusion générale (1); calcul et conclusion pour 8 (1).

### A02-14 · Diviseurs par paires · 4 points
Trouver toutes les dimensions entières positives d'un rectangle d'aire 36 cm², à échange longueur-largeur près. Quel rectangle a le plus petit périmètre ?

**Corrigé.** Le petit côté ne dépasse pas √36=6. Les diviseurs de 36 au plus égaux à 6 sont 1,2,3,4,6. Les paires sont (1,36),(2,18),(3,12),(4,9),(6,6). Leurs périmètres valent 74,40,30,26,24 cm; le carré a le plus petit.  
**Barème.** Borne (1); paires exhaustives (1); périmètres (1); minimum (1).
