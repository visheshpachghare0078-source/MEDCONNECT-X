# Inference

The first inference feature is the experimental verified-doctor name ranker in
`backend/app/ml/doctor_discovery_ranker.py`. It uses character n-gram TF-IDF
similarity over the current approved doctor directory and only ranks candidates
for a name query explicitly entered by the user. It does not infer medical
specialties, interpret symptoms, or recommend clinical care. The backend keeps
the original directory response schema and still requires the user to choose a
doctor.

This is a retrieval baseline, not a validated clinical model or a personalized
recommendation system. See
[`../models/doctor-discovery-name-ranker.md`](../models/doctor-discovery-name-ranker.md)
for its scope and evaluation plan.
