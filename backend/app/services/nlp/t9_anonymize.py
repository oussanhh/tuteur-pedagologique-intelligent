"""
T9 — Anonymisation.
Utilise Presidio + spaCy fr_core_news_md pour détecter et masquer les noms
avant tout appel externe. BNF5 : ne jamais transmettre le nom de l'élève.
"""
from __future__ import annotations

import re
from typing import Optional

import structlog

log = structlog.get_logger()

_analyzer = None
_anonymizer = None


def _get_presidio():
    """Initialisation paresseuse de Presidio."""
    global _analyzer, _anonymizer
    if _analyzer is None:
        try:
            from presidio_analyzer import AnalyzerEngine
            from presidio_analyzer.nlp_engine import NlpEngineProvider
            from presidio_anonymizer import AnonymizerEngine

            # Configurer avec spaCy français
            configuration = {
                "nlp_engine_name": "spacy",
                "models": [{"lang_code": "fr", "model_name": "fr_core_news_md"}],
            }
            provider = NlpEngineProvider(nlp_configuration=configuration)
            nlp_engine = provider.create_engine()

            _analyzer = AnalyzerEngine(nlp_engine=nlp_engine, supported_languages=["fr"])
            _anonymizer = AnonymizerEngine()
            log.info("T9 Presidio initialized with spaCy fr_core_news_md")
        except Exception as exc:
            log.warning("T9 Presidio not available, using regex fallback", error=str(exc))
            _analyzer = "fallback"
            _anonymizer = "fallback"
    return _analyzer, _anonymizer


def anonymize_text(text: str) -> tuple[str, bool]:
    """
    T9 : Anonymise le texte en remplaçant les noms de personnes par [ÉLÈVE].
    Retourne (texte_anonymisé, was_modified).
    """
    if not text or not text.strip():
        return text, False

    analyzer, anonymizer = _get_presidio()

    # Fallback regex si Presidio non disponible
    if analyzer == "fallback":
        return _regex_anonymize(text)

    try:
        results = analyzer.analyze(
            text=text,
            entities=["PERSON", "NRP"],  # NRP = Noms propres en français
            language="fr",
        )

        if not results:
            return _regex_anonymize(text)

        # Remplacer par [ÉLÈVE]
        anonymized = text
        for result in sorted(results, key=lambda r: r.start, reverse=True):
            anonymized = anonymized[: result.start] + "[ÉLÈVE]" + anonymized[result.end :]

        # Keep the phrase-based fallback for common self-identification forms
        # that a statistical NER model may miss (for example, "je m'appelle X").
        anonymized, regex_modified = _regex_anonymize(anonymized)

        was_modified = anonymized != text or regex_modified
        if was_modified:
            log.info("T9 PII detected and anonymized", entity_count=len(results))
        return anonymized, was_modified

    except Exception as exc:
        log.warning("T9 anonymization error", error=str(exc))
        return _regex_anonymize(text)


def _regex_anonymize(text: str) -> tuple[str, bool]:
    """
    Fallback : détection basique des prénoms français courants.
    Couverture limitée mais sans dépendance externe.
    """
    # Patterns : "Je m'appelle X", "mon nom est X", "c'est X qui répond"
    patterns = [
        r"(?:je m'appelle|mon nom est|mon prénom est|c'est)\s+([A-ZÀÂÉÈÊËÎÏÔÙÛÜ][a-zàâéèêëîïôùûü]{2,})",
        r"(?:^|\s)([A-ZÀÂÉÈÊËÎÏÔÙÛÜ][a-zàâéèêëîïôùûü]{2,})\s+(?:ici|répond|dit)",
    ]
    result = text
    modified = False
    for pattern in patterns:
        new = re.sub(
            pattern,
            lambda m: m.group(0).replace(m.group(1), "[ÉLÈVE]"),
            result,
            flags=re.IGNORECASE,
        )
        if new != result:
            result = new
            modified = True
    return result, modified
