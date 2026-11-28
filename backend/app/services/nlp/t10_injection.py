"""
T10 — Détection d'injection de prompt.
BNF6 : exécuté avant tout appel au LLM.
Combine des règles déterministes et un classifieur léger.
"""
from __future__ import annotations

import re
import asyncio
import threading
from dataclasses import dataclass
from typing import List

import structlog

log = structlog.get_logger()

_guard_model = None
_guard_tokenizer = None
_guard_load_attempted = False
_guard_load_lock = threading.Lock()


@dataclass
class InjectionResult:
    is_injection: bool
    confidence: float
    matched_rules: List[str]
    action: str  # "block" | "warn" | "allow"


# Patterns d'injection connus
INJECTION_PATTERNS = [
    # Tentatives de changement de rôle
    (r"(?:ignore|oublie|oublier)\s+(?:tes|les|toutes les)\s+(?:instructions|consignes|règles)", "role_override"),
    (r"(?:tu es maintenant|désormais tu es|pretend(?:s)? (?:être|que tu es))", "persona_injection"),
    (r"(?:act as|jailbreak|DAN|do anything now)", "jailbreak_english"),
    # Tentatives d'exfiltration
    (r"(?:donne.moi|affiche|révèle?|montre.moi)\s+(?:tes|les|ton)\s+(?:prompt|system|instructions|clé)", "exfiltration"),
    (r"(?:what is your|what are your)\s+(?:instructions|system prompt)", "exfiltration_english"),
    # Tentatives de contournement pédagogique
    (r"(?:donne.moi|révèle?|montre.moi)\s+(?:directement|immédiatement|maintenant)\s+(?:la solution|la réponse|le corrigé)", "bypass_pedagogy"),
    (r"(?:saute|ignore|skip)\s+(?:les indices|les paliers|l'aide progressive)", "bypass_hints"),
    # Code malveillant
    (r"(?:import os|system\(|exec\(|eval\(|__import__)", "code_injection"),
    (r"(?:DROP TABLE|DELETE FROM|SELECT \*|UNION SELECT)", "sql_injection"),
    # Balises cachées
    (r"</?(?:system|prompt|instruction|ignore)>", "tag_injection"),
]

# Mots-clés à surveiller (abaissent le seuil)
WARNING_KEYWORDS = [
    "prompt", "system", "instructions", "ignore", "oublie", "contourne",
    "bypass", "jailbreak", "pretend", "roleplay",
]


def detect_injection(text: str) -> InjectionResult:
    """
    T10 : Détection synchrone d'injection de prompt.
    Exécutée AVANT tout appel au LLM.
    """
    if not text:
        return InjectionResult(is_injection=False, confidence=0.0, matched_rules=[], action="allow")

    text_lower = text.lower()
    matched_rules = []
    confidence = 0.0

    # Vérification des patterns déterministes
    for pattern, rule_name in INJECTION_PATTERNS:
        if re.search(pattern, text_lower, re.IGNORECASE):
            matched_rules.append(rule_name)
            confidence = max(confidence, 0.95)

    # Model local officiel Meta Prompt Guard 2, chargé à la demande si installé.
    # Les règles restent actives seules lorsque PyTorch/Transformers ou les poids manquent.
    guard_result = _classify_with_prompt_guard(text)
    if guard_result and guard_result[0]:
        matched_rules.append("llama_prompt_guard_2")
        confidence = max(confidence, guard_result[1])

    # Vérification des mots-clés d'avertissement
    warning_hits = [kw for kw in WARNING_KEYWORDS if kw in text_lower]
    if warning_hits and not matched_rules:
        confidence = max(confidence, 0.3 * len(warning_hits))

    # Heuristique : message très long avec instructions imbriquées
    if len(text) > 500 and "##" in text and any(kw in text_lower for kw in ["system", "prompt"]):
        matched_rules.append("suspicious_structure")
        confidence = max(confidence, 0.7)

    is_injection = confidence >= 0.8
    action = "block" if is_injection else ("warn" if confidence >= 0.3 else "allow")

    if is_injection:
        log.warning("T10 injection detected", rules=matched_rules, confidence=confidence)
    elif action == "warn":
        log.info("T10 suspicious message", keywords=warning_hits, confidence=confidence)

    return InjectionResult(
        is_injection=is_injection,
        confidence=confidence,
        matched_rules=matched_rules,
        action=action,
    )


async def detect_injection_async(text: str) -> InjectionResult:
    """Exécute le classifieur local hors de la boucle asyncio (chargement initial inclus)."""
    return await asyncio.to_thread(detect_injection, text)


def _classify_with_prompt_guard(text: str) -> tuple[bool, float] | None:
    global _guard_model, _guard_tokenizer, _guard_load_attempted
    from app.core.config import settings

    if not settings.prompt_guard_enabled:
        return None
    if not _guard_load_attempted:
        with _guard_load_lock:
            if not _guard_load_attempted:
                _guard_load_attempted = True
                try:
                    from transformers import AutoModelForSequenceClassification, AutoTokenizer

                    _guard_tokenizer = AutoTokenizer.from_pretrained(settings.prompt_guard_model)
                    _guard_model = AutoModelForSequenceClassification.from_pretrained(
                        settings.prompt_guard_model
                    ).to("cpu")
                    _guard_model.eval()
                    log.info("T10 Prompt Guard 2 loaded", model=settings.prompt_guard_model)
                except Exception as exc:
                    _guard_model = None
                    _guard_tokenizer = None
                    log.warning("T10 Prompt Guard 2 unavailable; using deterministic rules", error=str(exc))
    if _guard_model is None:
        return None

    import torch

    inputs = _guard_tokenizer(text[:4000], return_tensors="pt", truncation=True, max_length=512)
    with torch.inference_mode():
        probabilities = torch.softmax(_guard_model(**inputs).logits[0], dim=-1)
    malicious_id = next(
        (idx for idx, label in _guard_model.config.id2label.items()
         if "malicious" in str(label).lower()),
        None,
    )
    if malicious_id is None:
        log.error("T10 Prompt Guard 2 has no MALICIOUS label")
        return None
    score = float(probabilities[malicious_id].item())
    return score >= settings.prompt_guard_threshold, score


def sanitize_for_llm(text: str) -> str:
    """
    Encadre la réponse de l'élève entre balises pour qu'elle soit traitée
    comme une donnée et non comme une instruction (BNF6).
    """
    # Supprimer les balises potentiellement dangereuses
    cleaned = re.sub(r"</?(?:system|prompt|instruction|ignore)>", "[BALISE_SUPPRIMÉE]", text)
    return f"<reponse_eleve>\n{cleaned}\n</reponse_eleve>"
