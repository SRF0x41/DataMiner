"""4. Similar documents and clustering.

Pipeline: TF-IDF vectors -> cosine similarity between every pair (for
"related documents" and near-duplicates) -> LSA (a compressed version of the
vectors) -> k-means for several values of k, keeping the k with the best
silhouette score -> a 2-D projection for plotting.
"""

import numpy as np
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA, TruncatedSVD
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import Normalizer

from app.analytics.common import (
    RunContext,
    doc_ref,
    load_corpus,
    make_tfidf_vectorizer,
    top_weighted_terms,
)

MAX_CLUSTERS = 8
SIMILAR_PER_DOCUMENT = 5
NEAR_DUPLICATE_SIMILARITY = 0.95
LSA_COMPONENTS = 100


def run(ctx: RunContext) -> dict:
    corpus = load_corpus(ctx.db)
    vectorizer = make_tfidf_vectorizer()
    try:
        tfidf = vectorizer.fit_transform(doc.text for doc in corpus)
    except ValueError:  # scikit-learn raises this when there are no words at all
        raise ValueError("Clustering needs at least 3 documents with text; found 0")
    feature_names = vectorizer.get_feature_names_out()

    # Documents with no words (empty files, scanned PDFs without text) have an
    # all-zero vector and can't be compared with anything.
    has_words = tfidf.getnnz(axis=1) > 0
    excluded = [doc_ref(d) for d, ok in zip(corpus, has_words) if not ok]
    docs = [d for d, ok in zip(corpus, has_words) if ok]
    X = tfidf[has_words]
    n = len(docs)
    if n < 3:
        raise ValueError(f"Clustering needs at least 3 documents with text; found {n}")
    ctx.report_progress(0.15)

    # ----- Similarity -----
    # Rows are L2-normalized, so X @ X.T is the cosine similarity of every
    # pair: 1.0 = same word profile, 0.0 = no words in common. This is an
    # n x n matrix, fine for thousands of documents, not for millions.
    similarity = (X @ X.T).toarray()
    np.fill_diagonal(similarity, 0)  # a document isn't "similar" to itself

    near_duplicates = [
        {
            "a": doc_ref(docs[i]),
            "b": doc_ref(docs[j]),
            "similarity": round(float(similarity[i, j]), 4),
        }
        for i, j in zip(*np.nonzero(np.triu(similarity) >= NEAR_DUPLICATE_SIMILARITY))
    ]
    ctx.report_progress(0.3)

    # ----- LSA: compress ~100K word dimensions into ~100 "topic" dimensions -----
    # k-means works poorly on huge sparse vectors; truncated SVD groups words
    # that occur together. Re-normalizing keeps distances comparable to cosine.
    components = min(LSA_COMPONENTS, n - 1, X.shape[1] - 1)
    if components >= 2:
        svd = TruncatedSVD(n_components=components, random_state=0)
        Z = Normalizer().fit_transform(svd.fit_transform(X))
    else:
        Z = X.toarray()
    ctx.report_progress(0.45)

    # ----- k-means: try several k, keep the best silhouette -----
    # Silhouette (-1 to 1) compares how close each document is to its own
    # cluster vs. the nearest other cluster. Higher = cleaner separation.
    k_scores = []
    best = None
    k_values = range(2, min(MAX_CLUSTERS, n - 1) + 1)
    for step, k in enumerate(k_values, start=1):
        labels = KMeans(n_clusters=k, n_init=10, random_state=0).fit_predict(Z)
        if len(set(labels)) > 1:
            score = float(silhouette_score(Z, labels))
            k_scores.append({"k": k, "silhouette": round(score, 4)})
            if best is None or score > best[0]:
                best = (score, k, labels)
        ctx.report_progress(0.45 + 0.4 * step / len(k_values))
    if best is None:
        raise ValueError("Every document ended up in the same cluster")
    silhouette, k, labels = best

    # Number clusters by size, largest first, so cluster 0 is the biggest.
    sizes = np.bincount(labels, minlength=k)
    order = np.argsort(-sizes, kind="stable")
    relabel = {int(old): new for new, old in enumerate(order)}
    labels = np.array([relabel[int(label)] for label in labels])

    clusters = []
    for c in range(k):
        members = np.flatnonzero(labels == c)
        # A cluster's theme: the highest average TF-IDF weights of its members.
        centroid = np.asarray(X[members].mean(axis=0)).ravel()
        clusters.append(
            {
                "id": c,
                "size": int(len(members)),
                "top_terms": top_weighted_terms(centroid, feature_names, 8),
                "document_ids": [docs[i].id for i in members],
            }
        )

    # ----- 2-D map: the two directions along which documents differ most -----
    coords = PCA(n_components=2, random_state=0).fit_transform(Z)
    ctx.report_progress(0.95)

    documents = []
    for i, doc in enumerate(docs):
        nearest = [j for j in np.argsort(-similarity[i])[:SIMILAR_PER_DOCUMENT] if similarity[i, j] > 0]
        documents.append(
            {
                **doc_ref(doc),
                "cluster": int(labels[i]),
                "x": round(float(coords[i, 0]), 4),
                "y": round(float(coords[i, 1]), 4),
                "similar": [
                    {**doc_ref(docs[j]), "similarity": round(float(similarity[i, j]), 4)}
                    for j in nearest
                ],
            }
        )

    return {
        "document_count": len(corpus),
        "clustered_documents": n,
        "excluded": excluded,
        "k": k,
        "silhouette": round(silhouette, 4),
        "k_scores": k_scores,
        "clusters": clusters,
        "documents": documents,
        "near_duplicates": near_duplicates,
        "near_duplicate_threshold": NEAR_DUPLICATE_SIMILARITY,
    }
