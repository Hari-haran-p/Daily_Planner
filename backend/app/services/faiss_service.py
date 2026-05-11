import os
import json
import numpy as np
from pathlib import Path
from app.config import get_settings

settings = get_settings()

try:
    import faiss
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False


class FAISSService:
    def __init__(self, index_name: str, dimension: int = 768):
        self.index_name = index_name
        self.dimension = dimension
        self.index_path = Path(settings.faiss_index_dir) / f"{index_name}.faiss"
        self.meta_path = Path(settings.faiss_index_dir) / f"{index_name}_meta.json"
        self.index = None
        self.metadata: list[dict] = []
        self._load()

    def _load(self):
        if not FAISS_AVAILABLE:
            return
        Path(settings.faiss_index_dir).mkdir(parents=True, exist_ok=True)
        if self.index_path.exists():
            self.index = faiss.read_index(str(self.index_path))
            if self.meta_path.exists():
                self.metadata = json.loads(self.meta_path.read_text())
        else:
            self.index = faiss.IndexFlatL2(self.dimension)

    def _save(self):
        if not FAISS_AVAILABLE or self.index is None:
            return
        faiss.write_index(self.index, str(self.index_path))
        self.meta_path.write_text(json.dumps(self.metadata))

    def add(self, vectors: list[list[float]], metas: list[dict]) -> list[int]:
        if not FAISS_AVAILABLE or not vectors:
            return []
        arr = np.array(vectors, dtype="float32")
        start_id = self.index.ntotal
        self.index.add(arr)
        self.metadata.extend(metas)
        self._save()
        return list(range(start_id, start_id + len(vectors)))

    def search(self, query_vector: list[float], k: int = 5) -> list[dict]:
        if not FAISS_AVAILABLE or self.index is None or self.index.ntotal == 0:
            return []
        arr = np.array([query_vector], dtype="float32")
        distances, indices = self.index.search(arr, min(k, self.index.ntotal))
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx >= 0 and idx < len(self.metadata):
                results.append({"metadata": self.metadata[idx], "distance": float(dist)})
        return results

    def reset(self):
        if not FAISS_AVAILABLE:
            return
        self.index = faiss.IndexFlatL2(self.dimension)
        self.metadata = []
        self._save()


syllabus_index = FAISSService("syllabus_index")
study_patterns_index = FAISSService("study_patterns_index")
