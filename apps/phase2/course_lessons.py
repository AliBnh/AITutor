"""Original lesson extensions and scoped answers for the BIOF catalogue."""
import re
import unicodedata

OUTSIDE = re.compile(r"\b(?:integrales?|primitives?|derivee?s?|equations? differentielles?|"
                     r"transformation de fourier|transformee de fourier|matrices?|nombres complexes|"
                     r"series de taylor|limite d une suite)\b")


LESSONS = {
    "CH1_NUMBER_SETS": (
        ("Reconnaître un entier naturel", ("ensemble n", "entier naturel", "ℕ", "zero naturel"),
         "$\\mathbb{N}$ est l’ensemble des entiers naturels : $0, 1, 2, 3, \\ldots$. Un nombre y appartient s’il est entier et positif ou nul. Par exemple, $6$ et $0$ y appartiennent ; $-6$ et $1/2$ n’y appartiennent pas."),
        ("Classer un nombre", ("classer", "ensemble z", "rationnel", "irrationnel"),
         "Cherche le plus petit ensemble qui contient le nombre. $-12$ est un entier négatif, donc le plus petit est $\\mathbb{Z}$. Pour $7/8$, transforme la fraction en $875/1000$ : l’écriture décimale est finie mais la valeur n’est pas entière."),
        ("Décider si une fraction est décimale", ("fraction", "decimale", "denominateur"),
         "Réduis d’abord la fraction. Par exemple, $14/35=2/5=4/10$. La présence du facteur $7$ dans $35$ ne suffit pas pour exclure une écriture décimale parce qu’il disparaît après réduction. En revanche, $4/15$ reste irréductible et son dénominateur contient $3$."),
    ),
    "CH2_ARITHMETIC_N": (("Calculer quotient et reste", ("division", "quotient", "reste"),
        "Cherche le plus grand multiple du diviseur qui ne dépasse pas le dividende. Pour $52$ divisé par $7$, $7\\times7=49$ puis $52-49=3$. Comme $0\\le3<7$, le quotient est $7$ et le reste $3$. Un reste égal au diviseur signifie qu’il faut augmenter le quotient."),
        ("Distinguer PGCD et PPCM", ("pgcd", "ppcm", "multiple commun"),
         "Pour $12=2^2\\times3$ et $18=2\\times3^2$, le PGCD prend les exposants minimaux et vaut $6$. Le PPCM prend les exposants maximaux et vaut $36$. Le premier sert à partager en groupes identiques, le second à trouver un prochain rendez-vous commun.")),
    "CH3_VECTORS": (("Calculer un déplacement", ("vecteur", "coordonnees", "chasles"),
        "Pour aller de $A(2,-1)$ à $B(5,3)$, soustrais départ à arrivée : $\\overrightarrow{AB}=(3,4)$. Dans l’autre sens, tu obtiens $(-3,-4)$. Pour enchaîner deux déplacements, écris l’arrivée du premier comme le départ du second : $\\overrightarrow{AB}+\\overrightarrow{BC}=\\overrightarrow{AC}$."),),
    "CH4_PROJECTION": (("Construire un projeté", ("projection", "projete", "orthogonale"),
        "Trace par le point une droite dans la direction de projection, puis trouve son intersection avec la droite support. Pour projeter orthogonalement $A(4,-2)$ sur l’axe horizontal, trace la verticale d’abscisse $4$. Son intersection est $(4,0)$. La direction de projection doit couper la droite support."),),
    "CH5_ORDER_R": (("Transformer une inégalité", ("inegalite", "encadrement", "ordre"),
        "Ajoute la même quantité aux deux membres sans changer le sens. Pour multiplier ou diviser par un nombre négatif, inverse le sens. Par exemple, $-1<x\\le3$ donne $-6\\le-2x<2$. Une borne stricte reste stricte même lorsqu’elle change de côté."),),
    "CH6_LINE_PLANE": (("Déterminer une équation de droite", ("droite", "pente", "directeur"),
        "Pour les points $(1,4)$ et $(3,8)$, la pente vaut $(8-4)/(3-1)=2$. Écris $y=2x+b$ et remplace le premier point : $b=2$. Le second point vérifie bien $8=2\\times3+2$. Si les abscisses sont égales, utilise une équation verticale $x=c$."),),
    "CH7_POLYNOMIALS": (("Retrouver les coefficients d’un polynôme", ("coefficient", "second degre", "polynome"),
        "Pour un second degré, écris $P(x)=ax^2+bx+c$. Si $P(0)=1$, alors $c=1$. Si $P(1)=4$ et $P(-1)=2$, tu obtiens $a+b=3$ et $a-b=1$. En additionnant, $a=2$ ; puis $b=1$. Vérifie les trois valeurs et contrôle que $a\\ne0$."),
        ("Reconnaître une racine", ("racine", "facteur", "factoriser"),
         "Un nombre $r$ est racine de $P$ si $P(r)=0$. Par exemple, $P(x)=x^2-16=(x-4)(x+4)$, donc les racines sont $4$ et $-4$. Développe les facteurs pour contrôler ton résultat.")),
    "CH8_EQUATIONS": (("Résoudre puis vérifier", ("equation", "systeme", "inconnue"),
        "Pour $3(x-1)=x+7$, développe puis regroupe : $3x-3=x+7$, donc $2x=10$. La solution $x=5$ donne $12$ des deux côtés. Avec un dénominateur qui dépend de $x$, exclue d’abord ses zéros et vérifie la solution dans l’équation d’origine."),),
    "CH9_TRIG_RULES": (("Convertir degrés et radians", ("radian", "degre", "conversion"),
        "Le demi-tour vaut $180^\\circ=\\pi$ radians. Pour passer des degrés aux radians, multiplie par $\\pi/180$. Ainsi $135^\\circ=3\\pi/4$. Pour faire l’inverse, multiplie par $180/\\pi$. Conserve le signe de l’angle pendant la conversion."),),
    "CH10_TRIG_EQUATIONS": (("Trouver les angles admissibles", ("sinus", "cosinus", "periode", "angle"),
        "Pour $\\cos x=0$ dans $[0,2\\pi[$, repère les deux points du cercle dont l’abscisse est nulle. Ils donnent $\\pi/2$ et $3\\pi/2$. Pour une solution sur tous les réels, ajoute les tours complets. Pour un intervalle donné, vérifie chaque borne."),),
    "CH11_FUNCTIONS": (("Distinguer image et antécédent", ("image", "antecedent", "fonction"),
        "Si $f(x)=x^2+2$, l’image de $3$ est $11$. Pour les antécédents de $11$, résous $x^2+2=11$. Sur $\\mathbb{R}$, les deux solutions sont $-3$ et $3$. Une valeur peut avoir plusieurs antécédents ou aucun."),),
    "CH12_TRANSFORMATIONS": (("Construire un symétrique central", ("symetrie", "milieu", "image"),
        "Si $O(2,1)$ est le centre et $A(5,0)$, impose que $O$ soit le milieu de $[AA']$. Alors $A'=(2\\times2-5,2\\times1-0)=(-1,2)$. Vérifie que la moyenne des deux abscisses vaut $2$ et celle des ordonnées vaut $1$."),),
    "CH13_DOT_PRODUCT": (("Calculer un produit scalaire", ("scalaire", "orthogonal", "perpendiculaire"),
        "Dans un repère orthonormé, multiplie les coordonnées correspondantes et additionne. Pour $(1,2)$ et $(4,-2)$, le résultat est $1\\times4+2\\times(-2)=0$. Les deux vecteurs étant non nuls, ils sont orthogonaux."),),
    "CH14_SPACE_GEOMETRY": (("Justifier une perpendicularité à un plan", ("plan", "perpendiculaire", "espace"),
        "Pour montrer qu’une droite est perpendiculaire à un plan, trouve deux droites sécantes de ce plan auxquelles elle est perpendiculaire. Dans un pavé droit, une arête verticale est perpendiculaire à deux arêtes horizontales de la base qui se rencontrent à son pied. Une seule droite ne suffit pas."),),
    "CH15_STATISTICS": (("Calculer une moyenne pondérée", ("moyenne", "effectif", "statistique"),
        "Si deux élèves ont $8$ et trois élèves ont $13$, le total des points vaut $2\\times8+3\\times13=55$. Divise par l’effectif total $5$ : la moyenne est $11$. Pour la médiane, ordonne les cinq valeurs et lis celle du milieu, ici $13$."),),
}


def normalize(question):
    return " ".join(re.findall(r"\w+", "".join(c for c in unicodedata.normalize("NFD", question.casefold())
                                                 if not unicodedata.combining(c))))


def focused_answer(code, question):
    normalized = f" {normalize(question)} "
    ranked = [(len(alias), answer) for _, aliases, answer in LESSONS.get(code, ()) for alias in aliases
              if f" {normalize(alias)} " in normalized]
    return max(ranked, default=(0, ""), key=lambda match: match[0])[1]
