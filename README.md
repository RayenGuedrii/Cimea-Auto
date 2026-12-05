# Cimea Auto

Script Python qui surveille le portail **CIMEA DiploMe** et avance automatiquement dans l'assistant de demande jusqu'à l'étape de **paiement**, puis s'arrête pour vous laisser payer vous-même.

## Fonctionnement

- Ouvre une fenêtre Chrome (Playwright) avec un **profil persistant** (`./cimea_browser_profile`) : vous vous connectez à la main la première fois, la session est ensuite réutilisée.
- Recharge la page du service toutes les **20 à 40 secondes** (délai aléatoire).
- Clique sur les boutons « Next / Continue / Save and next » pour avancer dans l'assistant.
- Si le bandeau *« maximum limit of requests »* est affiché, il attend et réessaie.
- Dès que la vraie page de paiement apparaît, il **s'arrête**, émet un bip et laisse le navigateur ouvert.

> Le script ne lit, ne stocke et ne saisit jamais votre mot de passe ni vos données de carte.

## Installation

```bash
python -m venv venv
venv\Scripts\activate        # Linux/macOS : source venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## Utilisation

```bash
python cimea_auto.py                     # démarre immédiatement
python cimea_auto.py --wait-until 13:00  # attend 13:00 (heure de Rome) avant de démarrer
```

## Configuration

Les constantes en haut de `cimea_auto.py` peuvent être ajustées :

| Constante | Rôle |
|---|---|
| `MIN_POLL_SECONDS` / `MAX_POLL_SECONDS` | Intervalle entre deux rechargements |
| `BUTTON_TEXT_PATTERNS` | Libellés des boutons pour avancer |
| `PAYMENT_READY_HINTS` | Mots qui indiquent que la page de paiement est ouverte |
| `LIMIT_BANNER_TEXT` | Texte du bandeau « limite atteinte » |

## Technologies

Python 3.9+ · Playwright
