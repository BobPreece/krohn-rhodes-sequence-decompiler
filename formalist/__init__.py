"""Zero-trust independent proof-checking kernel package for krohn-rhodes-sequence-decompiler."""

from typing import Any

__all__ = [
    "CertError",
    "VALID_VERDICTS",
    "VALID_REGIMES",
    "analyze_transformation_monoid",
    "hasse_witt_diag",
    "hilbert_symbol_p",
    "loads_ledger_json",
    "verify_claim",
    "verify_ledger_dict",
    "verify_ledger_file",
]


def __getattr__(name: str) -> Any:
    if name in __all__:
        from formalist import cert_kernel

        return getattr(cert_kernel, name)
    raise AttributeError(f"module 'formalist' has no attribute {name!r}")
