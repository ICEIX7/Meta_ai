# Spoken Health Information

Medical answers should explain the requested condition and typical symptoms, practical risk reduction/self-care, general treatment approaches, and concrete criteria for routine appointments versus emergency care. They must not diagnose, prescribe personal medication/doses, promise cures, or invent severity stages. When current emergency symptoms are reported, guidance prioritizes immediate care over a long explanation or further questions.

The allergy reference now resolves directly to NHS rather than a generic search. Its reviewed Thai fallback covers immune reactions, triggers/symptoms, reducing exposure, professional treatment, recurrent/disruptive symptoms, and emergency signs. Veterinary requests keep their existing separate path. Review date: 2026-10-21. Sources: https://www.nhs.uk/conditions/allergies/ ; https://www.nhs.uk/conditions/allergic-rhinitis/ ; https://www.nhs.uk/conditions/anaphylaxis/ . This fallback is general educational content, not a claim that a source was fetched in the current request.

Reference-page text is labelled untrusted. Medical search selection is restricted to the configured authority hosts. If retrieval fails, the prompt states that limitation; an unknown-condition fallback no longer claims a page was read. A URL alone is not retrieval evidence.

Spoken reference-only answers retain medical explanations and red flags instead of replacing them with browser action-success messages. A local browser failure does not erase otherwise available information; it is disclosed separately. Approval/denial controls remain unchanged. Mixed actions are not treated as reference-only.

Speech normalization now accepts up to 3,000 characters rather than silently cutting at 1,100. Emergency guidance is placed early. Very long answers remain bounded; this does not guarantee complete narration of arbitrary-length medical documents.

Automated verification covers fallback content, animal/human separation, reader/model failure paths, and preservation of health narration versus generic action feedback. No clinical validation or diagnostic capability is claimed.

## Hives and Model Deadlines

`ลมพิษ`, `ลม พิษ`, `hives` and `urticaria` route to medical information, including spoken filler such as `และโลก อ่าลมพิษคืออะไร`. The patient's displayed words are not silently rewritten. Simple definition requests use reviewed local NHS hives education without an LLM or reference-fetch roundtrip. Requests mentioning personal symptoms, medication dosage, or animals are excluded from that definition shortcut. Other medical model calls have a twelve-second synthesis deadline (or the existing shorter configured timeout); source retrieval still has its own timeout. This is not a guarantee of twelve-second end-to-end voice response.

The reviewed hives fallback separates urgent symptoms from the two-day non-improvement criterion. It does not characterize every hive eruption as an allergy or diagnose a rash. Source reviewed 2026-10-21: https://www.nhs.uk/conditions/hives/ . Tests fail if the simple-definition path attempts to invoke the model or network and cover slow-model fallback separately.
