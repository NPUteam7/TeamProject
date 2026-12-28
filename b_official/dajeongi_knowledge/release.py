"""Development-only release. Building a plan never creates or grants permission."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from time import sleep
from uuid import uuid4

from dajeongi_knowledge.embedding import BASE_URL, MODEL

PROJECT = Path(__file__).resolve().parents[1]
APPROVAL = PROJECT / "private" / "gate1c-release.json"
ROOT = PROJECT / "artifacts" / "gate1c_dev"
PURPOSE = "gate1c-first-dense-development-v1"


@dataclass(frozen=True)
class Scope:
    sources: tuple[str, ...]
    documents: tuple[tuple[str, str], ...]
    questions: tuple[tuple[str, str], ...]
    snapshot: str
    gold_sha256: str
    profile: str

    def manifest(self):
        return dict(purpose=PURPOSE, sources=list(self.sources), endpoint=BASE_URL+"/embeddings",
                    model=MODEL, profile=self.profile, snapshot=self.snapshot,
                    gold_sha256=self.gold_sha256, documents=dict(self.documents),
                    questions=dict(self.questions), top_k=10, domain=None)

    @property
    def digest(self):
        data = json.dumps(self.manifest(), sort_keys=True, separators=(",", ":"))
        return sha256(data.encode()).hexdigest()

    @property
    def keys(self):
        return frozenset(key for _, key in self.documents + self.questions)

    @property
    def directory(self):
        return ROOT / "development" / self.digest


class ReleaseDenied(PermissionError):
    """Explicit scope/config denial, separate from filesystem errors."""


def require_release(scope):
    if type(scope) is not Scope or not scope.documents or not scope.questions:
        raise ReleaseDenied("missing development scope")
    try:
        grant = json.loads(APPROVAL.read_text("utf-8-sig"))
    except (FileNotFoundError, ValueError):
        raise ReleaseDenied("missing development approval") from None
    if (type(grant) is not dict or set(grant) != {
            "purpose", "scope_sha256", "external_transfer", "development_storage"}
            or grant["purpose"] != PURPOSE or grant["scope_sha256"] != scope.digest
            or grant["external_transfer"] is not True or grant["development_storage"] is not True):
        raise ReleaseDenied("development approval mismatch")
    return scope.keys


def check_path(scope, root, space, *, cache=False):
    require_release(scope)
    expected = scope.directory / "cache" if cache else scope.directory
    if (Path(root).resolve() != expected.resolve() or space.collection_name != scope.profile
            or expected.resolve() != expected.absolute()):
        raise ReleaseDenied("development boundary mismatch")


def save_json(path, value):
    """Retry only local writes on transient Windows sharing violations, never HTTP."""
    data = json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+"\n"
    tmp = path.with_name(path.stem+"-"+uuid4().hex+".tmp")
    tmp.write_text(data, encoding="utf8")
    for attempt in range(8):
        try:
            tmp.replace(path)
            return
        except PermissionError:
            if attempt == 7:
                raise
            sleep(min(.02 * 2**attempt, .5))
