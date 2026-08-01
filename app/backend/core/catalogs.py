"""Controlled vocabularies shared by the curriculum/protocol features.

Kept next to the demand status constants in `core/security.py`, following the
same pattern: plain string constants + a valid-values list the routers check
against, and a label map used by the Excel exports.

The ~100 professions are deliberately NOT listed here: the field is stored as
free text and the dropdown is driven by the frontend (`src/lib/catalogs.ts`).
Validating it server-side would only mean keeping two long lists in sync.
"""

# --- Escolaridade ---------------------------------------------------------
EDUCATION_FUNDAMENTAL = "fundamental"
EDUCATION_TECNICO = "tecnico"
EDUCATION_MEDIO = "medio"
EDUCATION_SUPERIOR = "superior"

VALID_EDUCATION = [
    EDUCATION_FUNDAMENTAL,
    EDUCATION_TECNICO,
    EDUCATION_MEDIO,
    EDUCATION_SUPERIOR,
]

EDUCATION_LABELS = {
    EDUCATION_FUNDAMENTAL: "Ensino Fundamental",
    EDUCATION_TECNICO: "Técnico",
    EDUCATION_MEDIO: "Ensino Médio",
    EDUCATION_SUPERIOR: "Ensino Superior",
}


def education_label(education: str) -> str:
    return EDUCATION_LABELS.get(education, education or "")


# --- Situação profissional do currículo -----------------------------------
CURRICULO_AGUARDANDO_VAGA = "aguardando_vaga"
CURRICULO_TRABALHANDO = "trabalhando"
CURRICULO_DEMITIDO = "demitido"

VALID_CURRICULO_STATUSES = [
    CURRICULO_AGUARDANDO_VAGA,
    CURRICULO_TRABALHANDO,
    CURRICULO_DEMITIDO,
]

CURRICULO_STATUS_LABELS = {
    CURRICULO_AGUARDANDO_VAGA: "Aguardando Vaga",
    CURRICULO_TRABALHANDO: "Trabalhando",
    CURRICULO_DEMITIDO: "Demitido",
}


def curriculo_status_label(status: str) -> str:
    return CURRICULO_STATUS_LABELS.get(status, status or "")


# --- Distritos ------------------------------------------------------------
# Demands created before this list existed may hold free text (the CEP lookup
# used to write the city here), so nothing validates existing rows against it.
DISTRICTS = ["1", "2", "3", "4"]
