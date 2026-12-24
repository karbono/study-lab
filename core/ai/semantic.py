"""Small local latent semantic index. No model or documents leave the host."""
import math
from collections import Counter


def index(counts):
    if not 24 <= len(counts) <= 5000:
        return None
    try:
        import numpy as np
    except ImportError:
        return None
    frequency = Counter(w for doc in counts for w in doc)
    words = [w for w,n in frequency.most_common() if 2 <= n <= len(counts)*0.6][:2200]
    if len(words)<20:
        return None
    ids = {w:i for i,w in enumerate(words)}
    weights = np.array([math.log((len(counts)+1)/(frequency[w]+1)) for w in words],dtype="f")
    matrix = np.zeros((len(counts),len(words)),dtype="f")
    for row,doc in enumerate(counts):
        for w,count in doc.items():
            if w in ids:
                matrix[row,ids[w]] = math.log1p(count)
    matrix *= weights
    matrix /= np.maximum(1e-8,np.linalg.norm(matrix,axis=1,keepdims=True))
    # Randomized truncated SVD with a fixed seed and two power iterations.
    k = min(64,len(words)//2,len(counts)//2)
    sample = matrix @ np.random.default_rng(42).standard_normal((len(words),k+8),dtype="f")
    for _ in range(2):
        sample = matrix @ (matrix.T @ np.linalg.qr(sample)[0])
    basis = np.linalg.svd(np.linalg.qr(sample)[0].T @ matrix,full_matrices=False)[2][:k].T
    docs = matrix @ basis
    docs /= np.maximum(1e-8,np.linalg.norm(docs,axis=1,keepdims=True))

    def scores(terms):
        query = np.zeros(len(words),dtype="f")
        for term in terms:
            if term in ids:
                query[ids[term]] = weights[ids[term]]
        projected = query @ basis
        return docs @ (projected / max(1e-8,float(np.linalg.norm(projected))))
    return scores
