from pathlib import Path
from zipfile import ZipFile

from blind_smbc.package_data import package_data
from smbc_scraper.best import load_best, ranked_runs
from smbc_scraper.transcribe import run_path
from smbc_scraper.transcripts import append_record

from .test_dataset import record


def test_pages_archive_matches_ranking() -> None:
    expected = {"smbc_ground_truth.csv"}
    expected.update(f"runs/{run}/transcripts.jsonl" for run in ranked_runs())
    with ZipFile("blind_smbc/site-data.zip") as archive:
        assert set(archive.namelist()) == expected
        assert all(entry.file_size for entry in archive.infolist())


def test_package_includes_only_site_inputs(tmp_path: Path) -> None:
    data = tmp_path / "out"
    data.mkdir()
    (data / "smbc_ground_truth.csv").write_text("slug\na\n", encoding="utf-8")
    (data / "comic.png").write_bytes(b"image")
    ranking = tmp_path / "best.json"
    ranking.write_text('{"runs":[{"run":"base"}]}', encoding="utf-8")
    item = record("a")
    item.response_id = "private"
    append_record(run_path(data, "base"), item)
    append_record(run_path(data, "other"), item)
    destination = tmp_path / "site-data.zip"
    package_data(data, ranking, destination)

    unpacked = tmp_path / "unpacked"
    with ZipFile(destination) as archive:
        assert set(archive.namelist()) == {
            "smbc_ground_truth.csv",
            "runs/base/transcripts.jsonl",
        }
        archive.extractall(unpacked)
    restored = load_best(unpacked, ranking)["a"].record
    assert restored.transcript == item.transcript
    assert restored.response_id is None
    assert restored.completion_tokens is None
