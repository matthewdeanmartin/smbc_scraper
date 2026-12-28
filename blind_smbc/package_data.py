"""Package the comic index and ranked transcripts for a clean Pages checkout."""

from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from smbc_scraper.best import ranked_runs
from smbc_scraper.core.files import write_bytes_atomic
from smbc_scraper.transcribe import run_path
from smbc_scraper.transcripts import TranscriptRecord

# Keep the fields required to read a transcript, omitting request IDs, image
# hashes, provider details and billing data.
FIELDS = {
    name for name, field in TranscriptRecord.model_fields.items() if field.is_required()
}


def package_data(data: Path, ranking: Path, destination: Path) -> None:
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        # ZipInfo uses a fixed timestamp so rebuilding unchanged inputs is stable.
        index = data / "smbc_ground_truth.csv"
        archive.writestr(ZipInfo(index.name), index.read_bytes(), ZIP_DEFLATED)
        for run in ranked_runs(ranking):
            path = run_path(data, run)
            with path.open(encoding="utf-8") as source:
                lines = [
                    TranscriptRecord.model_validate_json(line).model_dump_json(
                        include=FIELDS
                    )
                    for line in source
                    if line.strip()
                ]
            if not lines:
                raise ValueError(f"No transcripts in {path}")
            name = path.relative_to(data).as_posix()
            archive.writestr(ZipInfo(name), "\n".join(lines) + "\n", ZIP_DEFLATED)
    write_bytes_atomic(destination, buffer.getvalue())


if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    package_data(here.parent / "out", here.parent / "best.json", here / "site-data.zip")
