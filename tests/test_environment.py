"""Credential tests use synthetic values and never contact Google."""
import pytest

from verdantrock_leads.multi_source.google_places import GooglePlaces
from verdantrock_leads.multi_source.types import ProviderError


class NoNetwork:
    def request(self, *args, **kwargs):
        raise AssertionError("Network requests are forbidden in credential tests")


def test_adapter_loads_explicit_dotenv_without_network(tmp_path, monkeypatch, capsys, caplog):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text('GOOGLE_MAPS_API_KEY="synthetic-file-key" # comment\n', encoding="utf-8")
    adapter = GooglePlaces(NoNetwork(), dotenv_path=env_file)
    headers, _, _ = adapter._headers("search", "ids")
    assert headers["X-Goog-Api-Key"] == "synthetic-file-key"
    assert headers["X-Goog-FieldMask"] == "places.id,nextPageToken"
    assert not capsys.readouterr().out and not caplog.text


def test_process_environment_takes_precedence(tmp_path, monkeypatch):
    monkeypatch.setenv("GOOGLE_MAPS_API_KEY", "synthetic-process-key")
    env_file = tmp_path / ".env"
    env_file.write_text("GOOGLE_MAPS_API_KEY=synthetic-file-key\n", encoding="utf-8")
    headers, _, _ = GooglePlaces(NoNetwork(), dotenv_path=env_file)._headers("search", "ids")
    assert headers["X-Goog-Api-Key"] == "synthetic-process-key"


@pytest.mark.parametrize("content", [None, "GOOGLE_MAPS_API_KEY=\n", 'GOOGLE_MAPS_API_KEY="   "\n'])
def test_missing_or_blank_credentials_fail_safely(tmp_path, monkeypatch, content):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    env_file = tmp_path / ".env"
    if content is not None:
        env_file.write_text(content, encoding="utf-8")
    with pytest.raises(ProviderError, match="^missing_api_key$"):
        GooglePlaces(NoNetwork(), dotenv_path=env_file)._headers("search", "ids")


def test_no_variable_interpolation_or_command_execution(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    monkeypatch.setenv("DOTENV_FIXTURE", "must-not-expand")
    env_file = tmp_path / ".env"
    env_file.write_text("GOOGLE_MAPS_API_KEY='${DOTENV_FIXTURE}$(command)'\n", encoding="utf-8")
    headers, _, _ = GooglePlaces(NoNetwork(), dotenv_path=env_file)._headers("search", "ids")
    assert headers["X-Goog-Api-Key"] == "${DOTENV_FIXTURE}$(command)"


def test_bom_and_custom_variable_supported(tmp_path, monkeypatch):
    monkeypatch.delenv("FIXTURE_MAPS_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("FIXTURE_MAPS_KEY=synthetic-custom-key\n", encoding="utf-8-sig")
    headers, _, _ = GooglePlaces(NoNetwork(), {"api_key_env": "FIXTURE_MAPS_KEY"},
                               dotenv_path=env_file)._headers("search", "ids")
    assert headers["X-Goog-Api-Key"] == "synthetic-custom-key"


def test_unreadable_dotenv_error_omits_file_content(tmp_path, monkeypatch):
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_bytes(b"\xffsynthetic-sensitive-text")
    with pytest.raises(ProviderError, match="^dotenv_read_error$"):
        GooglePlaces(NoNetwork(), dotenv_path=env_file)._headers("search", "ids")


def test_default_path_is_project_root_independent_of_cwd(tmp_path, monkeypatch):
    from verdantrock_leads import environment
    monkeypatch.delenv("GOOGLE_MAPS_API_KEY", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("GOOGLE_MAPS_API_KEY=synthetic-default-key\n", encoding="utf-8")
    monkeypatch.setattr(environment, "DEFAULT_ENV_PATH", env_file)
    other = tmp_path / "other"
    other.mkdir()
    monkeypatch.chdir(other)
    headers, _, _ = GooglePlaces(NoNetwork())._headers("search", "ids")
    assert headers["X-Goog-Api-Key"] == "synthetic-default-key"
