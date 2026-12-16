require_relative "base"

module Fal
  module Models
    # https://fal.ai/models/fal-ai/elevenlabs/speech-to-text/scribe-v2 — used in reviews to verify sung lyrics.
    # fal-ai/whisper has no published price on DeepSpace and fal-ai/wizper returns segments only, so this uses
    # ElevenLabs Scribe v2 and returns its words in Whisper's shape: "text" plus "chunks" [{ "timestamp" => [s, e], "text" }].
    class Whisper < Base
      ENDPOINT = "fal-ai/elevenlabs/speech-to-text/scribe-v2".freeze
      DEFAULTS = { language_code: "en", tag_audio_events: false, diarize: false }.freeze

      def transcribe(audio_url:, chunk_level: nil, **opts)
        result = call(audio_url: audio_url, **opts)
        words = Array(result.output["words"]).select { |w| w["type"] == "word" }
        result.output = result.output.merge("chunks" => words.map { |w| { "timestamp" => [w["start"], w["end"]], "text" => w["text"] } })
        result
      end
    end
  end
end
