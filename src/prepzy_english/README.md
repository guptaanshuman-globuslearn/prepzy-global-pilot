# Prepzy English assessment core

This is the scoring contract for the IELTS/TOEFL product. It is deliberately not a fake
"AI band predictor". A score is released only when the supplied model has passed the configured
calibration gate. Otherwise the system abstains.

The production orchestration layer should supply:

1. task-specific rubric scores;
2. an overall score on the task's native scale;
3. model and calibration version identifiers;
4. benchmark evidence sufficient for autonomous release.

Speech tasks additionally require audio-quality and transcription confidence gates before scoring.
