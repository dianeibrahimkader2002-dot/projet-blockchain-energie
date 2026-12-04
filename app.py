import streamlit as st
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from web3 import Web3
import solcx

st.set_page_config(page_title="Garanties d'Origine Blockchain", page_icon="☀️", layout="wide")

DEFAULT_RPC_URL = "http://127.0.0.1:7545"
DEFAULT_CONTRACT_ADDRESS = "0xD10D670600fe5Ac2F08Abc99713d9B5f525a8038"

def format_hex(val):
    h = val.hex()
    return h if h.startswith("0x") else f"0x{h}"

@st.cache_resource
def charger_abi():
    solcx.install_solc("0.8.20")
    with open("GarantieOrigine.sol", "r", encoding="utf-8") as f:
        source_code = f.read()

    compiled = solcx.compile_source(
        source_code,
        output_values=["abi"],
        solc_version="0.8.20"
    )
    _, contract_interface = compiled.popitem()
    return contract_interface["abi"]

# --- BARRE LATERALE : CONNEXION GANACHE & CONTRAT ---
with st.sidebar:
    st.header("⚙️ Réseau Blockchain")
    rpc_url = st.text_input("URL RPC (Ganache) :", value=DEFAULT_RPC_URL)
    contract_input = st.text_input("Adresse du Smart Contract :", value=DEFAULT_CONTRACT_ADDRESS)

w3 = Web3(Web3.HTTPProvider(rpc_url))

if not w3.is_connected():
    st.error("❌ Impossible de se connecter à Ganache (`http://127.0.0.1:7545`). Vérifiez que le logiciel Ganache est bien ouvert sur votre PC !")
    st.stop()

try:
    contract_address = Web3.to_checksum_address(contract_input.strip())
    code = w3.eth.get_code(contract_address)
    if code == b"" or code == b"\x00":
        st.warning(
            "⚠️ Aucun Smart Contract trouvé à cette adresse sur Ganache.\n\n"
            "Si vous avez redémarré Ganache, redéployez `GarantieOrigine.sol` depuis Remix + MetaMask et collez la nouvelle adresse dans la barre de gauche."
        )
        st.stop()
except Exception:
    st.error("❌ Adresse de contrat invalide.")
    st.stop()

abi = charger_abi()
contrat = w3.eth.contract(address=contract_address, abi=abi)
comptes = w3.eth.accounts
COMPTE_PRODUCTEUR = comptes[1] if len(comptes) > 1 else comptes[0]
COMPTE_CONSOMMATEUR = comptes[2] if len(comptes) > 2 else comptes[0]

def simuler_production_solaire(avec_fraude=False, seed=42):
    rng = np.random.default_rng(seed)
    heures = np.arange(0, 24)

    ensoleillement = np.maximum(0, np.sin((heures - 6) * np.pi / 14))
    ensoleillement[heures < 6] = 0
    ensoleillement[heures > 20] = 0

    prod_theorique = np.round(ensoleillement * 85, 1)

    bruit = rng.normal(0, 3, size=24)
    prod_mesuree = np.maximum(0, np.round(prod_theorique + bruit, 1))
    prod_mesuree[heures < 6] = 0
    prod_mesuree[heures > 20] = 0

    if avec_fraude:
        prod_mesuree[2] = 65.0
        prod_mesuree[13] = 180.0

    df = pd.DataFrame({
        "Heure": [f"{h:02d}h" for h in heures],
        "Ensoleillement (%)": np.round(ensoleillement * 100, 0),
        "Attendu_kWh": prod_theorique,
        "Mesure_IoT_kWh": prod_mesuree
    })

    df["Anomalie"] = df["Mesure_IoT_kWh"] > (df["Attendu_kWh"] * 1.25 + 10)
    return df

st.title("☀️ Traçabilité & Certification d'Énergie Verte (Blockchain + IoT)")
st.caption(
    f"Connecté à **Ganache** (`{rpc_url}`) | Smart Contract : `{contrat.address}` | "
    f"Blocs dans la chaîne : **{w3.eth.block_number + 1}**"
)

tab1, tab2, tab3 = st.tabs([
    "1️⃣ Producteur : Simulation IoT & Certification",
    "2️⃣ Consommateur : Vérification & Achat",
    "3️⃣ Explorateur de Blocs & Intégrité"
])

# --- ONGLET 1 : PRODUCTEUR ---
with tab1:
    st.subheader("Simulation des capteurs solaires (24h)")

    col_opt1, col_opt2 = st.columns(2)
    with col_opt1:
        localisation = st.selectbox("Centrale solaire :", ["Parc Solaire Lyon-Sud", "Ferme PV Montpellier", "Toiture Bordeaux"])
        seed = st.number_input("Jour simulé (graine météo) :", min_value=1, max_value=100, value=42)
    with col_opt2:
        simuler_fraude = st.toggle("🚨 Injecter une fraude capteur (pic suspect / nuit)", value=False)

    df = simuler_production_solaire(avec_fraude=simuler_fraude, seed=int(seed))
    st.line_chart(df.set_index("Heure")[["Attendu_kWh", "Mesure_IoT_kWh"]])

    nb_anomalies = int(df["Anomalie"].sum())
    total_kwh = int(df["Mesure_IoT_kWh"].sum())

    c1, c2, c3 = st.columns(3)
    c1.metric("Production mesurée totale", f"{total_kwh} kWh")
    c2.metric("Anomalies détectées (IA/Seuil)", f"{nb_anomalies} heure(s)")
    c3.metric("CO₂ potentiellement évité", f"{round(total_kwh * 0.45, 1)} kg")

    if nb_anomalies > 0:
        st.error("❌ **Certification refusée !** Des pics de production incohérents avec la météo ont été détectés :")
        st.dataframe(df[df["Anomalie"]], use_container_width=True)
    else:
        st.success("✅ **Données IoT validées !** Aucune anomalie détectée sur la journée.")
        if st.button("⛓️ Émettre la Garantie d'Origine sur la Blockchain", type="primary"):
            tx_hash = contrat.functions.emettreCertificat(
                COMPTE_PRODUCTEUR,
                total_kwh,
                "Solaire PV",
                localisation
            ).transact({"from": COMPTE_PRODUCTEUR})
            receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
            st.toast("Certificat gravé sur Ganache !", icon="🎉")
            st.success(
                f"Certificat émis dans le **Bloc #{receipt.blockNumber}** sur Ganache ! "
                f"Hash de transaction : `{format_hex(receipt.transactionHash)}`"
            )

# --- ONGLET 2 : CONSOMMATEUR ---
with tab2:
    st.subheader("Registre public et infalsifiable des Garanties d'Origine")

    nb_certs = contrat.functions.nombreCertificats().call()
    if nb_certs == 0:
        st.warning("Aucun certificat n'a encore été émis. Allez dans l'onglet 1 pour certifier une production.")
    else:
        liste_certs = []
        for i in range(nb_certs):
            cid, prod, kwh, src, loc, ts, consomme, conso_addr = contrat.functions.obtenirCertificat(i).call()
            liste_certs.append({
                "ID": cid,
                "Source": src,
                "Origine": loc,
                "Énergie (kWh)": kwh,
                "CO₂ évité (kg)": round(kwh * 0.45, 1),
                "Date": datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC"),
                "Producteur": prod[:10] + "...",
                "Statut": "🔴 Déjà consommé" if consomme else "🟢 Disponible",
                "Consommateur": conso_addr[:10] + "..." if consomme else "-"
            })

        st.dataframe(pd.DataFrame(liste_certs), use_container_width=True)

        st.divider()
        st.subheader("Vérifier et consommer un certificat (test anti-double comptage)")
        id_choisi = st.number_input("ID du certificat à utiliser :", min_value=0, max_value=nb_certs - 1, step=1)

        if st.button("⚡ Utiliser / Acheter cette énergie verte"):
            try:
                tx_hash = contrat.functions.consommerCertificat(
                    int(id_choisi),
                    COMPTE_CONSOMMATEUR
                ).transact({"from": COMPTE_CONSOMMATEUR})
                receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
                st.success(
                    f"✅ Certificat #{id_choisi} validé dans le **Bloc #{receipt.blockNumber}** "
                    f"et attribué au consommateur `{COMPTE_CONSOMMATEUR[:12]}...` !"
                )
                st.rerun()
            except Exception:
                st.error("🛡️ **Transaction rejetée par le Smart Contract !**\n\nRaison : ce certificat a déjà été consommé (impossible de revendre la même énergie verte deux fois).")

# --- ONGLET 3 : EXPLORATEUR DE BLOCS & VERIFICATION D'INTEGRITE ---
with tab3:
    st.subheader("Chaîne des blocs réels (Ganache) & Vérification d'intégrité")

    dernier_num = w3.eth.block_number
    blocs = [w3.eth.get_block(i, full_transactions=True) for i in range(dernier_num + 1)]

    chaine_valide = all(blocs[i].parentHash == blocs[i - 1].hash for i in range(1, len(blocs)))

    col_stat1, col_stat2 = st.columns(2)
    col_stat1.metric("Nombre total de blocs dans Ganache", len(blocs))
    col_stat2.metric("Transactions enregistrées", sum(len(b.transactions) for b in blocs))

    if st.button("🔍 Vérifier l'intégrité complète de la chaîne", type="primary"):
        if chaine_valide:
            st.success(
                f"✅ **Intégrité de la blockchain vérifiée ({len(blocs)} blocs) :** "
                "chaque bloc pointe exactement vers le hash du bloc précédent (`parentHash == bloc_précédent.hash`)."
            )
        else:
            st.error("❌ Rupture détectée dans le chaînage des blocs !")

    st.divider()

    for i, b in enumerate(blocs):
        b_hash = format_hex(b.hash)
        b_parent = format_hex(b.parentHash)
        b_date = datetime.fromtimestamp(b.timestamp, tz=timezone.utc).strftime("%d/%m/%Y %H:%M:%S UTC")

        with st.container(border=True):
            titre = f"📦 Bloc #{b.number}"
            if b.number == 0:
                titre += " — Bloc Genesis (Initialisation)"
            elif len(b.transactions) > 0:
                titre += f" — {len(b.transactions)} transaction(s)"

            st.markdown(f"### {titre}")
            c_left, c_right = st.columns(2)
            with c_left:
                st.write(f"**Horodatage :** `{b_date}`")
                st.write(f"**Hash du bloc :** `{b_hash}`")
            with c_right:
                if b.number == 0:
                    st.write(f"**Hash du bloc précédent (`parentHash`) :** `{b_parent}` *(aucun prédécesseur)*")
                else:
                    lien_ok = (b.parentHash == blocs[i - 1].hash)
                    badge = "✅ Lié au Bloc #" + str(b.number - 1) if lien_ok else "❌ Lien invalide"
                    st.write(f"**Hash du bloc précédent (`parentHash`) :** `{b_parent}` — {badge}")

            if len(b.transactions) == 0:
                st.caption("Aucune transaction (bloc initial de la blockchain).")
            else:
                for tx in b.transactions:
                    tx_h = format_hex(tx["hash"])
                    tx_from = tx["from"]
                    tx_to = tx["to"] if tx["to"] else "Déploiement du Smart Contract"

                    action_desc = "Déploiement du Smart Contract `GarantieOrigine`"
                    if tx["to"] and tx["to"].lower() == contrat.address.lower():
                        try:
                            fn, params = contrat.decode_function_input(tx["input"])
                            action_desc = f"Appel `{fn.fn_name}` → Paramètres : `{params}`"
                        except Exception:
                            action_desc = "Interaction avec le Smart Contract"

                    st.info(
                        f"**Transaction :** `{tx_h}`\n\n"
                        f"**Émetteur :** `{tx_from}` → **Destinataire :** `{tx_to}`\n\n"
                        f"**Données :** {action_desc}"
                    )

        if i < len(blocs) - 1:
            st.markdown("<div style='text-align:center; font-size:20px;'>⬇️ <i>chaîné via parentHash</i> ⬇️</div>", unsafe_allow_html=True)