# Chapitre 3 · Calcul vectoriel dans le plan

Dossier original candidat pour la Phase 0. Les exercices ne nécessitent pas de figure externe.

## Cours

La translation de vecteur AB transforme A en B. Deux vecteurs égaux ont même direction, même sens et même longueur, ou sont tous deux nuls. Le vecteur nul est AA; l’opposé de AB est BA. La relation de Chasles donne AB+BC=AC. Pour sommer deux vecteurs de même origine, on peut construire le parallélogramme. Soustraire un vecteur revient à ajouter son opposé.

Multiplier un vecteur u par un réel k multiplie sa longueur par |k| et inverse son sens si k<0. Deux vecteurs non nuls sont colinéaires si l’un est un multiple de l’autre. Le vecteur nul est colinéaire à tout vecteur. Pour prouver que trois points A, B et C sont alignés, vérifier la colinéarité de AB et AC. Pour reconnaître le milieu I de [AB], vérifier AI=IB.

Dans un repère, si A=(xA,yA) et B=(xB,yB), alors AB=(xB−xA,yB−yA). Les opérations vectorielles s’effectuent composante par composante. Les vecteurs (a,b) et (c,d) sont colinéaires si ad−bc=0, sans division par une composante qui pourrait être nulle. Un repère n’a pas besoin d’être orthonormé pour ces calculs.

## Exercices et corrigés

### V03-01 · Vecteur et opposé · 3 points
A=(−2,3) et B=(4,1). Calculer AB et BA et donner leur relation.

**Corrigé.** AB=(6,−2), BA=(−6,2), donc BA=−AB.  
**Barème.** AB (1); BA (1); opposition (1).

### V03-02 · Chasles · 3 points
Simplifier AB+CD+BC−AD, pour quatre points quelconques.

**Corrigé.** Réordonner en AB+BC+CD−AD. Les trois premiers termes donnent AD par Chasles; la différence vaut le vecteur nul.  
**Barème.** Réorganisation (1); deux applications de Chasles (1); résultat (1).

### V03-03 · Translation · 3 points
La translation qui envoie A=(1,2) sur B=(−3,4) envoie C=(2,−1) sur D. Trouver D et justifier.

**Corrigé.** AB=(−4,2). Puis CD=AB, d’où D=(−2,1).  
**Barème.** AB (1); égalité des déplacements (1); D (1).

### V03-04 · Parallélogramme · 4 points
A=(1,0), B=(4,2), C=(5,6). Trouver D pour que ABCD soit un parallélogramme, dans cet ordre.

**Corrigé.** Il faut AD=BC. BC=(1,4); donc D=(2,4). En vérification, DC=(3,2)=AB. Les directions AB et BC sont indépendantes car 3×4−2×1=10≠0.  
**Barème.** Relation (1); BC (1); D (1); vérification ou justification du critère et absence de dégénérescence (1).

### V03-05 · Milieu · 3 points
Le milieu de [AB] est M=(2,−1) et A=(−4,3). Déterminer B.

**Corrigé.** AM=(6,−4) et MB=AM. Donc B=(8,−5).  
**Barème.** AM (1); propriété vectorielle du milieu (1); B (1).

### V03-06 · Alignement · 4 points
A=(1,−2), B=(3,1), C=(−3,−8). Montrer que les trois points sont alignés et préciser si A est entre B et C.

**Corrigé.** AB=(2,3) et AC=(−4,−6)=−2AB. Ils sont colinéaires et de sens opposés. B et C sont sur deux demi-droites opposées d’origine A, donc A est entre eux.  
**Barème.** Deux vecteurs (1); multiple (1); alignement (1); position (1).

### V03-07 · Paramètre de colinéarité · 4 points
Trouver le réel t tel que u=(2,t) et v=(−6,9) soient colinéaires. Préciser le sens relatif.

**Corrigé.** Le déterminant vaut 18+6t. Il est nul uniquement pour t=−3. Alors v=−3u, donc les sens sont opposés.  
**Barème.** Déterminant (1); condition (1); t (1); sens (1).

### V03-08 · Décomposition · 4 points
Écrire w=(5,1) comme a(1,1)+b(1,−1). Montrer que le couple est unique.

**Corrigé.** Les composantes donnent a+b=5 et a−b=1. En additionnant, a=3 puis b=2. Ces équations imposent a puis b, et le couple obtenu les vérifie.  
**Barème.** Système (1); a (1); b (1); existence et unicité (1).

### V03-09 · Relation vectorielle · 4 points
A=(2,−1) et B=(8,2). Trouver P vérifiant PA+2PB=0. Justifier que P appartient à [AB].

**Corrigé.** PA=−AP et PB=AB−AP, donc 2AB−3AP=0. Ainsi AP=(2/3)AB=(4,2) et P=(6,1). Le coefficient 2/3 appartient à [0,1], donc P est sur le segment.  
**Barème.** Identités de Chasles (1); AP (1); P (1); appartenance (1).

### V03-10 · Preuve sans coordonnées · 4 points
Dans un triangle ABC, M et N sont les milieux de [AB] et [AC]. Démontrer que MN=(1/2)BC.

**Corrigé.** Par Chasles, MN=MA+AN=−(1/2)AB+(1/2)AC=(1/2)(BA+AC)=(1/2)BC.  
**Barème.** Chasles (1); relation de milieu pour M (1); relation de milieu pour N (1); factorisation et résultat (1).

### V03-11 · Vecteur sur une demi-droite · 3 points
A=(−1,2), B=(1,3). Le point C vérifie AC=3AB. Calculer C et préciser l'ordre des points.

**Corrigé.** AB=(2,1), donc AC=(6,3) et C=(5,5). Comme 3>1, B est entre A et C sur la demi-droite d'origine A.  
**Barème.** AB (1); C (1); ordre et justification (1).

### V03-12 · Égalité de milieux · 4 points
Dans un quadrilatère dont les sommets sont distincts, les diagonales [AC] et [BD] ont le même milieu I. Prouver AB=DC.

**Corrigé.** Chasles donne AB=AI+IB. Les conditions de milieu donnent AI=IC et IB=DI. Donc AB=DI+IC=DC.  
**Barème.** Décomposition (1); relation sur AC (1); relation sur BD (1); conclusion (1).

### V03-13 · Tester deux directions · 3 points
u=(0,4), v=(0,−2), w=(3,0). Dire lesquels sont colinéaires à u. Justifier sans diviser par la première composante de u.

**Corrigé.** v=(−1/2)u, donc v est colinéaire à u. Le déterminant de u et w vaut −12≠0, donc w ne l'est pas.  
**Barème.** Multiple (1); déterminant (1); conclusions (1).
