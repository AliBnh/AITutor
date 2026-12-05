"""Optional French feedback assistance on a closed vocabulary projection."""
import json
import os
import re
import unicodedata
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from redis import Redis

VOCABULARY = frozenset(
    "addition aire angle alignes angles axiale base calcul calculer cercle coefficient "
    "colineaires conclusion congruence constante continue coordonnees cosinus croissante decroissante "
    "demonstration determinant difference direction distance division domaine droite egalite equation "
    "equivalence exemple facteur fonction fraction hauteur hypothese identite implication "
    "inegalite intersection intervalle longueur milieu moyenne norme nombre ordre ordonnee "
    "orthogonal parallele perpendiculaire points polynome produit projection proportion "
    "quotient racine raison reciproque rectangle repere resultat signe sinus somme "
    "symetrie systeme tangente theoreme triangle union valeur variation vecteur".split()
)
REASONS = {
    "justify": "Reliez la propriété utilisée à une hypothèse de l’énoncé, puis justifiez votre conclusion.",
    "calculation": "Indiquez la relation utilisée et détaillez le calcul intermédiaire.",
    "notation": "Définissez les objets et les symboles que vous utilisez à cette étape.",
    "insufficient": "Ajoutez une ligne qui montre comment vous passez de vos données à votre conclusion.",
}


def project(text):
    # Only fixed math words can leave the service. No raw text, literals,
    # account details, identifiers, coordinates or prompt instructions leave it.
    normalized = "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))
    return [word for word in re.findall(r"[a-z]+", normalized) if word in VOCABULARY][:32]


def advice_for(criterion, working):
    key = os.getenv("GROQ_API_KEY")
    redis_url = os.getenv("AITUTOR_REDIS_URL")
    if not key or not redis_url:
        return None
    rubric = project(criterion.get("guidance") or "")
    lines = [project(line["working_latex"]) for line in working]
    lines = [line for line in lines if line][:12]
    if not rubric or not lines:
        return None
    with Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2) as quota:
        return _request_advice(key, quota, rubric, lines)


def _request_advice(key, quota, rubric, lines):
    if quota.exists("phase3:groq:backoff") or not quota.set("phase3:groq:pace", "1", ex=15, nx=True):
        return None
    count = quota.eval("""local n=redis.call('INCR',KEYS[1])
        if n==1 then redis.call('EXPIRE',KEYS[1],86400) end return n""", 1, "phase3:groq:daily")
    if count > 60:
        return None
    request = Request("https://api.groq.com/openai/v1/chat/completions", headers={
        "Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "AITutor/0.4",
    }, data=json.dumps({
        "model": os.getenv("AITUTOR_GROQ_MODEL", "openai/gpt-oss-20b"),
        "max_completion_tokens": 512, "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": "Choisis l'aide pédagogique la plus adaptée à partir des termes "
             "du barème et des termes du travail. Sans preuve suffisante, choisis insufficient. "
             "Ne déduis ni note ni erreur avérée. justify=justification, calculation=calcul, notation=notation."},
            {"role": "user", "content": json.dumps({"criterionTerms": rubric, "workingTerms": lines})},
        ],
        "response_format": {"type": "json_schema", "json_schema": {"name": "advice", "strict": True,
            "schema": {"type": "object", "properties": {"reason": {"type": "string", "enum": list(REASONS)}},
                       "required": ["reason"], "additionalProperties": False}}},
    }).encode())
    try:
        with urlopen(request, timeout=8) as result:
            response = json.loads(result.read(16384))
    except HTTPError as exc:
        if exc.code == 429:
            retry = exc.headers.get("Retry-After", "")
            quota.set("phase3:groq:backoff", "1", ex=min(86400, max(15, int(retry))) if retry.isdecimal() else 60)
        raise
    selection = json.loads(response["choices"][0]["message"]["content"])
    return REASONS[selection["reason"]]
