"""Binary classifiers on observed stable-network gaps. Train on independent seeds."""
import numpy as np

from .fault_stream import stream
from .matched_metrics import scores
from .evaluation import fit_model, predict


def examples(seeds):
    for seed in seeds:
        for fault in ("burst","restart","asymmetric","partition","crash"):
            samples, labels, _ = stream(seed, fault)
            for label in labels:
                if label.label >= 0:
                    truth = samples[int(label.started_ms//100)]["down"]
                    yield label.features, int(truth), int(label.label), label.confidence_weight


def sigmoid(score):
    return 1/(1+np.exp(-np.clip(score, -40, 40)))


def online_models(x, y, weights, test):
    """Online logistic regression and logistic boosting with fixed threshold stumps."""
    beta = np.zeros(x.shape[1]+1)
    thresholds = np.linspace(.1,.9,9)
    bins = (x[:,:,None] > thresholds).reshape(len(x),-1)
    leaves = np.zeros((bins.shape[1],2))
    indices = np.arange(len(leaves))
    for vector, bits, label, weight in zip(x, bins, y, weights, strict=True):
        features = np.r_[1.,vector]
        beta += .1*weight*(label-sigmoid(features@beta))*features
        side = bits.astype(int)
        # Each successive stump fits the logistic residual of preceding stages.
        prior = np.cumsum(leaves[indices,side])
        leaves[indices,side] += .005*weight*(label-sigmoid(prior))
    masks = (test[:,:,None]>thresholds).reshape(len(test),-1).astype(int)
    return {"Logistic":(test@beta[1:]+beta[0]>=0).astype(int),
            "Online boosted stumps":(leaves[indices,masks].sum(axis=1)>=0).astype(int)}


def stable_study(seeds):
    x, truth, derived, weights = map(np.asarray,zip(*examples(range(24))))
    test, actual, _, _ = map(np.asarray,zip(*examples(seeds)))
    predictions = online_models(x,derived,weights,test)
    predictions["Offline oracle"] = predict(fit_model(x,truth),test)
    predictions["Protocol MLP"] = predict(fit_model(x,derived,confidences=weights),test)
    return {name:scores(actual, guesses) for name,guesses in predictions.items()}
