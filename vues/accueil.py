"""Page « Pour toi » (accueil du membre) : bannière puis rubriques de recommandations en grilles de 4
(sélection perso, parce que tu as aimé, tendances, jumeau ciné, décennie, pépites, cinéma français, sagas).

Utilise     : config (affichage), donnees (interactions, membres), interface (barres, cartes, mise_en_page),
              medias (avatars), moteur (recommandation)
Utilisé par : app
"""
from __future__ import annotations

from html import escape

import numpy as np
import streamlit as st

from config.affichage import DECENNIE_LIB, FILMS_PAR_RANGEE
from config.reglages_moteur import LIBELLES
from donnees import interactions, membres
from etat.gel import degeler, geler
from interface.barres import gouts_html
from interface.cartes import grille
from interface.mise_en_page import banniere, colonnes, section, selon_ecran
from medias import avatars
from moteur.recommandation import pour_toi, similaires
from outils.texte import annee_entre_parentheses


def _melanger():
    """Bouton « Autre sélection » : passe aux 2 rangées suivantes de la sélection."""
    st.session_state["melange"] = st.session_state.get("melange", 0) + 1
    degeler("perso")


def afficher(ctx):
    """Page d'accueil : bannière, puis chaque rubrique l'une sous l'autre (une rubrique vide ne s'affiche pas)."""
    ss, cat, pr, p = st.session_state, ctx.cat, ctx.profil, ctx.p
    genres = _bienvenue(ctx)
    n_ligne = selon_ecran(ctx.mobile, FILMS_PAR_RANGEE)
    perso = geler("perso", lambda: pour_toi(cat, pr, p, ctx.comm, n=24), n_ligne)
    if not perso.indices:
        st.info("Ton profil est encore vide : ajoute quelques coups de cœur depuis Explorer !")
        return
    decal = (ss.get("melange", 0) * 2 * n_ligne) % max(1, len(perso.indices))
    selection = (perso.indices[decal:] + perso.indices[:decal])[: 2 * n_ligne]
    _selection_perso(ctx, perso, selection, genres)
    connus = ctx.connus()
    _parce_que_tu_as_aime(ctx, connus, n_ligne)
    _tendances(ctx, connus, n_ligne)
    _jumeau(ctx, connus, n_ligne)
    _tes_annees(ctx, n_ligne)
    _pepites(ctx, n_ligne)
    _cinema_francais(ctx, n_ligne)
    _sagas(ctx, connus, n_ligne)


def _bienvenue(ctx) -> str:
    """Ballons au premier passage, puis bannière. Renvoie les 3 premiers genres déclarés (texte)."""
    ss, m = st.session_state, ctx.membre
    if ss.pop("bienvenue", False):
        st.balloons()
        st.toast(f"Bienvenue à bord, {m['prenom']} ! +50 XP", icon="🚀")
    genres = ", ".join(ctx.prefs.get("genres", [])[:3]) or "à découvrir"
    banniere("Bon retour à <em>88 MPH</em>,", f"{m['prenom']} {m['nom']}".strip(),
             f"Flux calibré sur tes goûts ({escape(genres)}) · Clique sur une jaquette pour ouvrir sa fiche "
             "ou réagis avec ❤️ ➕ 🤮.")
    return genres


def _critere_principal_html(perso, selection) -> str:
    """Remplace les pastilles de genres quand il n'y en a pas : le critère qui a le plus pesé sur les films affichés
    (vide si aucun critère n'a apporté de points)."""
    totaux = {}
    for j in selection:
        for k, v in perso.contributions(j).items():
            totaux[k] = totaux.get(k, 0) + v
    cle = max(totaux, key=totaux.get, default=None)
    if cle is None or totaux[cle] <= 0:
        return ""
    return ('<div class="ft-gouts"><span class="lab">Ton flux en ce moment, critère principal :</span>'
            f'<span class="ft-gout">{escape(LIBELLES.get(cle, cle))}</span></div>')


def _selection_perso(ctx, perso, selection, genres):
    """🔥 Sélection personnelle + bouton « Autre sélection » (décale la sélection de 2 rangées)."""
    m = ctx.membre
    section(f"Sélection 88 MPH — pour {m['prenom']}",  # le titre occupe toute la largeur : le filet va jusqu'au bout
            f"Basée sur tes goûts ({genres}), {len(ctx.inter['like'])} favoris ❤️, {len(ctx.seances)} séances au carnet "
            f"et {len(ctx.inter['dislike'])} film(s) 🤮 écartés.", logo="B")
    c1, c2 = colonnes(ctx.mobile, [4, 1], vertical_alignment="bottom")
    with c1:
        puces = (gouts_html(perso.contexte.get("gouts", []), "Ton flux en ce moment :")
                 or _critere_principal_html(perso, selection))
        if puces:  # st.html refuse un contenu vide
            st.html(puces)
    with c2:
        st.button("Autre sélection", icon=":material/refresh:", on_click=_melanger, width="stretch")
    grille(ctx.cat, selection, "perso", "reco_accueil", inter=ctx.inter, res=perso)


def _parce_que_tu_as_aime(ctx, connus, n_ligne):
    """💿 Films proches du dernier film aimé."""
    cat, pr, p = ctx.cat, ctx.profil, ctx.p
    def calcul():
        if not pr.aimes:
            return None
        film = pr.aimes[-1]
        return film, similaires(cat, film, p, ctx.comm, exclure=list(connus - {film}), n=n_ligne)

    fige = geler("parceque", calcul, n_ligne)
    if fige:
        dernier, sim = fige
        section(f"Parce que tu as aimé {cat.df.titre[dernier]}{annee_entre_parentheses(cat.annee[dernier])}", "film → films proches",
                logo="E")
        grille(cat, sim.indices, "parceque", "reco_accueil", inter=ctx.inter, res=sim)


def _tendances(ctx, connus, n_ligne):
    """📈 Films les plus aimés par les membres ces 30 derniers jours (hors films déjà connus)."""
    cat = ctx.cat
    def calcul():
        tend = ctx.comm.tendances(30)
        if connus:
            tend[list(connus)] = 0
        return [int(k) for k in np.argsort(-tend)[:n_ligne] if tend[k] > 0]

    ordre = geler("tendances", calcul, n_ligne)
    if ordre:
        section("Tendances chez les membres", "les films les plus aimés ces 30 derniers jours", logo="F")
        grille(cat, ordre, "tendances", "reco_accueil", inter=ctx.inter)


def _jumeau(ctx, connus, n_ligne):
    """Coups de cœur du membre aux goûts les plus proches (« jumeau ciné »)."""
    cat, pr = ctx.cat, ctx.profil

    def calcul():
        _, voisins = ctx.comm.membre(pr.aimes, exclure_uid=ctx.uid, k=3)
        jumeau = membres.membre(voisins[0][0]) if voisins else None
        if not jumeau:
            return None
        tous = [cat.position[t] for t in interactions.interactions(jumeau["id"])["like"] if t in cat.position]
        return dict(jumeau), len(set(tous) & set(pr.aimes)), [k for k in tous if k not in connus][:n_ligne]

    fige = geler("jumeau", calcul, n_ligne)
    if fige and fige[2]:
        jumeau, communs, leurs = fige
        section(f'Les coups de cœur de {jumeau["pseudo"]}',
                f'Ton jumeau ciné · {communs} film{"s" if communs > 1 else ""} aimé{"s" if communs > 1 else ""} en commun',
                avatar_html=avatars.img(jumeau["avatar"], 44, rayon=11))
        grille(cat, leurs, "jumeau", "reco_accueil", inter=ctx.inter)


def _tes_annees(ctx, n_ligne):
    """📼 Le meilleur d'une décennie préférée (change à chaque nouveau film aimé)."""
    cat, pr, p = ctx.cat, ctx.profil, ctx.p
    def calcul():
        decs = list(ctx.prefs.get("decennies") or [])
        if not decs and pr.aimes:
            decs = [int(cat.decennie[pr.aimes[-1]])]
        if not decs:
            return None
        d = decs[len(pr.aimes) % len(decs)]
        return d, pour_toi(cat, pr, p, ctx.comm, n=n_ligne, filtre=cat.decennie == d)

    fige = geler("annees", calcul, n_ligne)
    if fige:
        d, res_d = fige
        section(f"Tes années {DECENNIE_LIB.get(d, d)}", "le meilleur de ta décennie préférée", logo="G")
        grille(cat, res_d.indices, f"dec{d}", "reco_accueil", inter=ctx.inter, res=res_d)


def _pepites(ctx, n_ligne):
    """💎 Films très bien notés mais peu vus en salles."""
    cat, pr, p = ctx.cat, ctx.profil, ctx.p
    pep = geler("pepites", lambda: pour_toi(cat, pr, dict(p, popularite=-5.0, qualite=max(p["qualite"], 4.0)), ctx.comm,
                                            n=n_ligne, filtre=(cat.qualite > 0.7) & (cat.pop < 0.45)), n_ligne)
    section("Pépites méconnues pour toi", "très bien notées, peu vues en salles", logo="H")
    grille(cat, pep.indices, "pepites", "reco_accueil", inter=ctx.inter, res=pep)


def _cinema_francais(ctx, n_ligne):
    """🇫🇷 Rubrique française, sauf pour les membres qui ont choisi « international »."""
    cat, pr, p = ctx.cat, ctx.profil, ctx.p
    if ctx.prefs.get("origine") != "international":
        fr = geler("francais", lambda: pour_toi(cat, pr, dict(p, francais=5.0), ctx.comm, n=n_ligne, filtre=cat.fr), n_ligne)
        section("Le meilleur du cinéma français", "coup de projecteur CNC", logo="I")
        grille(cat, fr.indices, "francais", "reco_accueil", inter=ctx.inter, res=fr)


def _sagas(ctx, connus, n_ligne):
    """🔗 Volets non vus des sagas dont le membre a aimé un film."""
    cat, pr = ctx.cat, ctx.profil
    def calcul():
        sagas = list(dict.fromkeys(cat.saga[k] for k in pr.aimes if cat.saga[k]))
        suite = [int(k) for s in sagas for k in np.where(cat.saga == s)[0] if k not in connus]
        return sorted(suite, key=lambda k: (cat.saga[k], cat.annee[k]))[:n_ligne]

    suite = geler("sagas", calcul, n_ligne)
    if suite:
        section("Sagas à compléter", "d'autres volets des sagas que tu aimes", logo="J")
        grille(cat, suite, "sagas", "reco_accueil", inter=ctx.inter)
