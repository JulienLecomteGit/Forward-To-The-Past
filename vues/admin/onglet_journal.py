"""Espace admin › onglet 📜 Journal & base : journal d'activité filtrable, taille de la base, copie
téléchargeable, suppression, ajout et recréation des membres fictifs (démo).

Utilise     : demo (generation), donnees (base, journal, membres, reglages), etat (actions, gel),
              interface (mise_en_page), outils (texte)
Utilisé par : vues (admin)
"""
from __future__ import annotations

import time

import pandas as pd
import streamlit as st

from demo.generation import generer as generer_demo
from donnees import base, journal, membres, reglages
from etat.actions import annoncer
from etat.gel import degeler
from interface.mise_en_page import section
from outils.texte import nombre_fr


def afficher(ctx, d):
    """Onglet 📜 Journal : derniers événements filtrables, base de données et membres fictifs."""
    e, m = d["evts"].copy(), d["membres"]
    pseudos = dict(zip(m.id, m.pseudo)) if len(m) else {}
    e["Membre"] = e.uid.map(lambda u: pseudos.get(u, "—") if pd.notna(u) else "—")
    types = sorted(e.type.unique())
    choix = st.multiselect("Types d'événements", types, default=types, key="j_types")
    vue = e[e.type.isin(choix)].sort_values("date", ascending=False).head(400)[["date", "Membre", "type", "detail"]]
    st.dataframe(vue.rename(columns={"date": "Date", "type": "Type", "detail": "Détail"}), hide_index=True, width="stretch", height=360)
    section("Base de données", str(base.CHEMIN_BDD))
    taille = base.CHEMIN_BDD.stat().st_size / 1e6 if base.CHEMIN_BDD.exists() else 0
    comptes = {t: base.requete(f"SELECT COUNT(*) n FROM {t}")[0]["n"] for t in ("utilisateurs", "interactions", "seances", "evenements")}
    cols = st.columns(5 if not ctx.mobile else 2)
    cols[0].metric("Taille", f"{taille:.1f} Mo")
    for c, (t, n) in zip(cols[1:], comptes.items()):
        c.metric(t.capitalize(), nombre_fr(n))
    if st.button("Préparer une copie de la base (.db)", icon=":material/database:", width="stretch"):
        with base.connexion() as con:
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        st.session_state.copie_bdd = base.CHEMIN_BDD.read_bytes()
    if st.session_state.get("copie_bdd"):
        st.download_button("Télécharger fttp.db", icon=":material/download:", data=st.session_state.copie_bdd, file_name="fttp.db",
                           mime="application/x-sqlite3", on_click="ignore", width="stretch")
    _membres_fictifs(ctx)


def _membres_fictifs(ctx):
    """Vider, ajouter ou recréer des membres fictifs. Les calculs (goûts des membres, tendances, jumeau ciné,
    recommandations) sont refaits dès l'affichage suivant."""
    ss = st.session_state
    fictifs = membres.nb_fictifs()
    reels = base.nb_membres() - fictifs
    section("Membres fictifs (démo)", f"{nombre_fr(fictifs)} fictifs · {nombre_fr(reels)} comptes réels")
    st.caption("Les vrais comptes ne sont jamais touchés. Après chaque action, les recommandations et les calculs "
               "entre membres sont refaits automatiquement.")
    tour = ss.get("fictifs_tour", 0)  # change après chaque action : les cases « Je confirme » se décochent
    c1, c2 = st.columns(2)
    with c1:
        with st.expander("🧹 Vider les membres fictifs"):
            st.caption("Supprime les membres fictifs, comptes de démonstration compris, avec leurs goûts, réactions, "
                       "carnets et journal. Ils ne reviennent pas au redémarrage.")
            ok = st.checkbox("Je confirme la suppression", key=f"vider_ok_{tour}", disabled=not fictifs)
            if st.button("Vider les fictifs", icon=":material/delete_sweep:", type="primary", key="vider_go",
                         disabled=not (fictifs and ok), width="stretch"):
                nb_supprimes = membres.supprimer_fictifs()
                reglages.noter_fictifs_retires(True)
                _terminer("admin_suppression_fictifs", {"membres": nb_supprimes},
                          f"{nb_supprimes} membres fictifs supprimés : recommandations recalculées", "🧹")
    with c2:
        with st.expander("➕ Ajouter ou recréer des membres fictifs"):
            st.caption("**Ajouter** complète les membres actuels. **Recréer** remplace tous les fictifs. Les premiers "
                       "créés sont les comptes de démonstration absents de la base.")
            nb = int(st.number_input("Nombre de membres fictifs", 1, 1000, 1, 1, key="fictifs_nb"))
            if st.button("Ajouter", icon=":material/person_add:", type="primary", key="ajout_go", width="stretch"):
                _generer(ctx, nb, remplacer=False)
            ok = st.checkbox("Je confirme le remplacement", key=f"regen_ok_{tour}")
            if st.button("Recréer les fictifs", icon=":material/group_add:", key="regen_go", disabled=not ok,
                         width="stretch"):
                _generer(ctx, nb, remplacer=True)


def _generer(ctx, nb: int, remplacer: bool):
    """Crée `nb` membres fictifs, en plus des actuels ou à leur place."""
    barre_progres = st.progress(0.0)
    stats = generer_demo(ctx.cat, nb, graine=int(time.time()) % 10_000, reset=remplacer,
                         progression=lambda x: barre_progres.progress(x))
    pluriel = "s" if nb > 1 else ""
    verbe = "recréé" if remplacer else "ajouté"
    _terminer("admin_regeneration" if remplacer else "admin_ajout_fictifs", stats,
              f"{nb} membre{pluriel} fictif{pluriel} {verbe}{pluriel} : recommandations recalculées",
              "♻️" if remplacer else "➕")


def _terminer(evenement: str, detail: dict, message: str, icone: str):
    """Note l'action au journal, oublie ce qui a été calculé avec les anciens membres et réaffiche la page.
    Les calculs entre membres se refont seuls : leur cache change dès que les réactions en base changent."""
    ss = st.session_state
    journal.journaliser(None, evenement, detail)  # sans membre : celui de la session a pu être supprimé
    degeler()  # sélections figées
    for cle in ("q_res", "q_ex", "inf_res", "inf_uid", "copie_bdd", "j_types"):
        ss.pop(cle, None)
    if ss.get("uid") and membres.membre(ss.uid) is None:
        ss.pop("uid")
    ss.fictifs_tour = ss.get("fictifs_tour", 0) + 1
    annoncer(message, icone)
    st.rerun()
