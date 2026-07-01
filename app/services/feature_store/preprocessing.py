from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import MaxAbsScaler, OneHotEncoder


TEXT_COLUMN = "text_combined"
NUMERIC_COLUMNS = [
    "price_log",
    "deal_probability_filled",
    "item_seq_number_log",
    "title_len",
    "description_len",
    "param_filled_count",
    "has_image",
    "activation_weekday",
    "activation_month",
]
CATEGORICAL_COLUMNS = [
    "category_name",
    "parent_category_name",
    "region",
    "city",
    "user_type",
]


def make_preprocessor() -> ColumnTransformer:
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", MaxAbsScaler()),
        ]
    )

    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", min_frequency=10)),
        ]
    )

    text_vectorizer = TfidfVectorizer(
        max_features=50000,
        ngram_range=(1, 2),
        min_df=5,
        max_df=0.95,
        sublinear_tf=True,
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("text", text_vectorizer, TEXT_COLUMN),
            ("numeric", numeric_pipeline, NUMERIC_COLUMNS),
            ("categorical", categorical_pipeline, CATEGORICAL_COLUMNS),
        ],
        sparse_threshold=0.3,
        remainder="drop",
    )
    return preprocessor
