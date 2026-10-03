from pathlib import Path

import joblib
import lightgbm as lgb
import numpy as np

from sklearn.isotonic import IsotonicRegression


MODEL_DIR=Path("models")
MODEL_DIR.mkdir(exist_ok=True)


FEATURES=[
    "amount",
    "transaction_count",
    "total_amount",
    "max_amount",
    "unique_receivers",
    "unique_devices",
    "unique_ips",
    "fanout",
    "fanin",
    "cross_border",
    "screening_hit",
]


def generate_training_data(n=10000):

    rng=np.random.default_rng(42)

    X=rng.random((n,len(FEATURES)))

    X[:,0]*=100000
    X[:,1]*=30
    X[:,2]*=500000
    X[:,3]*=100000
    X[:,4]*=20
    X[:,5]*=10
    X[:,6]*=20
    X[:,7]*=20
    X[:,8]*=20

    X[:,9]=rng.integers(0,2,n)
    X[:,10]=rng.integers(0,2,n)

    risk=(
        (X[:,0]>50000)*2
        +(X[:,1]>10)*2
        +(X[:,4]>8)*1
        +(X[:,5]>3)*1
        +(X[:,7]>8)*1
        +(X[:,8]>8)*1
        +(X[:,9]>0)*1
        +(X[:,10]>0)*5
    )

    y=(risk>=4).astype(int)

    return X,y


def train():

    X,y=generate_training_data()

    split=int(len(X)*0.8)

    X_train=X[:split]
    y_train=y[:split]

    X_cal=X[split:]
    y_cal=y[split:]

    model=lgb.LGBMClassifier(
        n_estimators=150,
        learning_rate=0.05,
        num_leaves=31,
        random_state=42
    )

    model.fit(
        X_train,
        y_train
    )

    raw=model.predict_proba(X_cal)[:,1]

    calibrator=IsotonicRegression(
        out_of_bounds="clip"
    )

    calibrator.fit(
        raw,
        y_cal
    )

    model.booster_.save_model(
        str(MODEL_DIR/"lightgbm_fraud.txt")
    )

    joblib.dump(
        calibrator,
        MODEL_DIR/"calibrator.joblib"
    )

    print("Models trained successfully.")


if __name__=="__main__":
    train()