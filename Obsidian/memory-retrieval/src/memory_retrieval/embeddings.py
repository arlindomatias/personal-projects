from importlib.metadata import version

import numpy as np
from fastembed import TextEmbedding
from huggingface_hub import snapshot_download
from tokenizers import Tokenizer

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
REPOSITORY = "Qdrant/paraphrase-multilingual-MiniLM-L12-v2-onnx-Q"
REVISION = "faf4aa4225822f3bc6376869cb1164e8e3feedd0"


class Embedder:
    dimension = 384

    def __init__(self, settings):
        if settings.embedding_model != MODEL:
            raise ValueError("This schema supports the configured multilingual MiniLM model only")
        self.version = f"{MODEL}@{REVISION}:fastembed-{version('fastembed')}:chunks-v1"
        cache = str(settings.model_cache.expanduser())
        model_path = snapshot_download(
            REPOSITORY,
            revision=REVISION,
            cache_dir=cache,
            allow_patterns=["*.json", "model_optimized.onnx"],
        )
        self.model = TextEmbedding(
            model_name=MODEL,
            cache_dir=cache,
            threads=settings.embedding_threads,
            specific_model_path=model_path,
        )
        self.tokenizer = Tokenizer.from_file(model_path + "/tokenizer.json")
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()

    def embed(self, texts):
        if any(len(self.tokenizer.encode(text).ids) > 128 for text in texts):
            raise ValueError("Embedding input exceeds the model's 128-token limit")
        vectors = list(self.model.embed(texts, batch_size=32))
        return [np.asarray(vector / np.linalg.norm(vector), dtype=np.float32) for vector in vectors]

    def query(self, text):
        if len(self.tokenizer.encode(text).ids) > 128:
            raise ValueError("Query exceeds the model's 128-token limit")
        return self.embed([text])[0]
