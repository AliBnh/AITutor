# Chapitre 5 · L’ordre dans ℝ

Dossier original candidat pour la Phase 0. Les bornes et les hypothèses de signe font partie des réponses.

## Cours

Comparer deux réels revient à étudier le signe de leur différence. Ajouter un même réel aux deux membres d’une inégalité conserve l’ordre. Multiplier par un réel positif conserve l’ordre; multiplier par un réel négatif l’inverse. On peut additionner des encadrements membre à membre. Pour encadrer une différence, encadrer d’abord l’opposé du second terme. Multiplier des encadrements directement exige de connaître les signes.

Sur ℝ₊, le carré conserve l’ordre; sur ℝ₋, il l’inverse. La racine carrée est croissante sur ℝ₊. L’inverse est décroissante sur chacun des intervalles ]−∞,0[ et ]0,+∞[. Un encadrement qui contient zéro ne donne pas un encadrement borné de l’inverse sans information supplémentaire.

La valeur absolue |x−a| est la distance de x à a sur la droite réelle. Pour r≥0, |x−a|≤r décrit [a−r,a+r]. Si r>0, |x−a|>r décrit les deux régions extérieures aux bornes. Pour des nombres arrondis, un encadrement doit préciser si ses bornes sont incluses et quelle précision est garantie.

## Exercices et corrigés

### O05-01 · Comparaison exacte · 3 points
Comparer 7/12 et 5/8 sans utiliser de valeur décimale.

**Corrigé.** Leur différence vaut (14−15)/24=−1/24 car le dénominateur commun est positif. Donc 7/12<5/8.  
**Barème.** Dénominateur commun (1); différence (1); comparaison (1).

### O05-02 · Opposé · 3 points
Si −4<x≤2, encadrer −3x.

**Corrigé.** Multiplier par −3 inverse les deux inégalités : 12>−3x≥−6. Donc −6≤−3x<12.  
**Barème.** Inversion (1); calcul des bornes (1); inclusions (1).

### O05-03 · Différence de deux encadrements · 4 points
Si 1≤x≤4 et −2≤y≤3, donner les bornes les plus serrées de x−2y, sans autre relation entre x et y.

**Corrigé.** −6≤−2y≤4. En ajoutant l’encadrement de x, −5≤x−2y≤8. Les couples (1,3) et (4,−2) atteignent les bornes.  
**Barème.** Encadrement de −2y (1); addition (1); borne basse atteinte (1); borne haute atteinte (1).

### O05-04 · Produit à signes mixtes · 4 points
Si −2≤x≤3 et 1≤y≤4, déterminer le plus petit et le plus grand produit xy possibles.

**Corrigé.** Pour tout y>0, −2y≤xy≤3y. Puis −2y≥−8 et 3y≤12. Les couples (−2,4) et (3,4) donnent −8 et 12.  
**Barème.** Utilisation de y>0 (1); borne basse (1); borne haute (1); atteinte (1).

### O05-05 · Carré sur un intervalle traversant zéro · 4 points
Déterminer les bornes exactes de x² si −3≤x≤2.

**Corrigé.** 0≤|x|≤3 et donc 0≤x²≤9. Le minimum est atteint en 0 et le maximum en −3.  
**Barème.** Valeur absolue (1); bornes du carré (1); minimum atteint (1); maximum atteint (1).

### O05-06 · Comparer deux racines · 3 points
Comparer √18 et 17/4 sans approximation décimale.

**Corrigé.** Les deux nombres sont positifs. √18 a pour carré 18=288/16; l’autre a pour carré 289/16. L’ordre des carrés donne √18<17/4.  
**Barème.** Positivité (1); carrés (1); conclusion (1).

### O05-07 · Inverse · 3 points
Si −5≤x≤−2, encadrer 1/x.

**Corrigé.** L’inverse est décroissante sur les réels strictement négatifs. Ainsi 1/(−2)≤1/x≤1/(−5), soit −1/2≤1/x≤−1/5.  
**Barème.** Domaine de signe (1); inversion de l’ordre (1); bornes (1).

### O05-08 · Distance à une valeur cible · 3 points
Une mesure x est acceptée lorsque |x−12|≤0,3. Donner l’intervalle exact d’acceptation.

**Corrigé.** −0,3≤x−12≤0,3. En ajoutant 12, on obtient [11,7 ; 12,3], bornes incluses.  
**Barème.** Équivalence avec une double inégalité (1); calcul (1); inclusions (1).

### O05-09 · Intersection d’intervalles · 3 points
Un réel x vérifie à la fois −2<x≤4 et x≥1. Décrire l’ensemble de ses valeurs et dire si 1 et 4 sont admissibles.

**Corrigé.** La contrainte x≥1 est plus forte que x>−2. Avec x≤4, on obtient [1,4]. Les deux bornes sont admissibles.  
**Barème.** Borne basse retenue (1); intervalle (1); vérification des bornes (1).

### O05-10 · Ordre et addition · 4 points
Si a≤b et c≤d, montrer que a+c≤b+d. À quelle condition y a-t-il égalité ?

**Corrigé.** (b+d)−(a+c)=(b−a)+(d−c). Les deux termes sont non négatifs, donc leur somme est non négative. Elle est nulle si et seulement si les deux termes sont nuls, soit a=b et c=d.  
**Barème.** Différence (1); signes (1); inégalité (1); égalité dans les deux sens (1).
