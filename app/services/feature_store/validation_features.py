def validate_feature_frame(df):
    return {"rows": len(df), "columns": list(df.columns)}
