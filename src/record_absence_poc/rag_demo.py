from __future__ import annotations

from pathlib import Path


def write_rag_mapping_table(path: Path) -> None:
    path.write_text(
        "\n".join(
            [
                "| RAG element | Fixed-frame analogue |",
                "| --- | --- |",
                "| Retrieved document | Record token |",
                "| Source annotation | Support bundle provenance signature |",
                "| Missing-information cue | Issue marker / unresolved tenure |",
                "| Access policy | Legality / closure constraint |",
                "| Later corrective retrieval | Record-grounded disclosure update |",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
