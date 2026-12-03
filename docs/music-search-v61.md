# Music Search Routing (v61)

The owner identified the 41.4-second timeout's request as
`นี่ว่าหาเพลงให้หน่อย`. The current Ollama model was confirmed as qwen3:8b,
8192 context, 100% GPU. This does not establish a general GPU performance fault.

The reproducible routing bugs were:

1. Backend music search recognized `หาเพลง` only at a start/space boundary,
   missing the request immediately following `นี่ว่า` without a space.
2. Frontend generic music handling recognized opening/playing but not finding
   music, and its prefix cleaner omitted that wake-word variant.
3. The voice fast path did not recognize `หาเพลง` as an explicit music command.

The fixes route supported wake variants and repeated polite prefixes through
the existing music-choice dialogue. A bare search request asks one genre/mood
question locally before dispatching anything to a language model, browser or
music service. Cancellation clears that dialogue without execution. A named
song remains a named search, not an invented spelling or generic replacement.
The backend also recognizes these requests with should_use_llm=false; a search
does not itself authorize autoplay. Existing title and playback checks remain.

Tests cover the exact utterance, wake variants, named English titles, conceptual
questions, mixed requests and cancellation. Browser smoke uses a typed version
of the transcript on desktop/mobile, with all backend calls mocked and speech
disabled; it checks zero command/model dispatch calls for the initial question.
It is not a live microphone, acoustic accuracy, search-result or playback test.

This fix eliminates an unnecessary model pass for the reproduced command; it
does not guarantee that every Qwen query, ASR operation or website is fast.
The saved local-only/Qwen selection is preserved and no credit is used.
