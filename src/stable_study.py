"""Three-class classifiers on observed stable-network gaps. Train on independent seeds."""
import numpy as np

from .gap_diagnostics import records
from .matched_metrics import scores
from .evaluation import fit_model, predict


def examples(seeds, audit=None):
    gaps = records(seeds)
    if audit is not None:
        audit.extend(gaps)
    for row in gaps:
        if row["status"] == "resolved":
            yield np.asarray(row["features"]), row["truth"], row["label"], row["weight"]


def sigmoid(score):
    return 1/(1+np.exp(-np.clip(score, -40, 40)))


def online_models(x, y, weights, test):
    """Online logistic regression and logistic boosting with fixed threshold stumps."""
    beta = np.zeros((x.shape[1]+1, 3))
    thresholds = np.linspace(.1,.9,9)
    bins = (x[:,:,None] > thresholds).reshape(len(x),-1)
    leaves = np.zeros((bins.shape[1],2,3))
    indices = np.arange(len(leaves))
    for vector, bits, label, weight in zip(x, bins, y, weights, strict=True):
        features = np.r_[1.,vector]
        target = np.eye(3)[label]
        beta += .1*weight*np.outer(features, target-sigmoid(features@beta))
        side = bits.astype(int)
        # Each successive stump fits the logistic residual of preceding stages.
        prior = np.cumsum(leaves[indices,side],axis=0)
        leaves[indices,side] += .005*weight*(target-sigmoid(prior))
    masks = (test[:,:,None]>thresholds).reshape(len(test),-1).astype(int)
    return {"Logistic":np.argmax(test@beta[1:]+beta[0],axis=1),
            "Online boosted stumps":np.argmax(leaves[indices,masks].sum(axis=1),axis=1)}


def stable_study(seeds):
    if set(seeds) & set(range(24)):
        raise ValueError("evaluation seeds overlap training seeds")
    x, truth, derived, weights = map(np.asarray,zip(*examples(range(24))))
    test, actual, _, _ = map(np.asarray,zip(*examples(seeds)))
    predictions = online_models(x,derived,weights,test)
    predictions["Oracle upper-bound reference"] = predict(fit_model(x,truth),test)
    predictions["Protocol MLP"] = predict(fit_model(x,derived,confidences=weights),test)
    return {name:scores(actual, guesses) for name,guesses in predictions.items()}
