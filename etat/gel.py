"""Sélections figées : tant que le membre reste sur la page, une réaction ❤️ ➕ 🤮 ne fait disparaître ni bouger
aucun film. Les sélections sont recalculées au changement de page (ou avec « Autre sélection »).

Utilise     : —
Utilisé par : etat (navigation), vues (accueil, explorer, fiche, machine, mes_films)
"""
from __future__ import annotations

import streamlit as st


def geler(nom: str, calcul, signature=None):
    """Renvoie la valeur mémorisée sous `nom` ; la recalcule si elle manque, si le membre ou la signature a changé."""
    memo = st.session_state.setdefault("gel", {})
    signature = (st.session_state.get("uid"), signature)
    if nom not in memo or memo[nom][0] != signature:
        memo[nom] = (signature, calcul())
    return memo[nom][1]


def degeler(nom: str | None = None) -> None:
    """Oublie une sélection figée, ou toutes."""
    if nom is None:
        st.session_state.pop("gel", None)
    else:
        st.session_state.get("gel", {}).pop(nom, None)
