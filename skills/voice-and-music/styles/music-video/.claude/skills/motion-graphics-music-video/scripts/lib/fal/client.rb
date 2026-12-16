require "excon"
require "json"
require "uri"
require "logger"
require "fileutils"
require "digest"
require "open3"

module Fal
  class Error < StandardError; end

  class RequestError < Error
    attr_reader :status, :body

    def initialize(status, body)
      @status = status
      @body = body
      super("fal request failed (#{status}): #{body}")
    end
  end

  # Runs fal models through the DeepSpace CLI, billed to the signed-in DeepSpace account (no fal key):
  #   deepspace integrations invoke fal/run-model  {model_id, input, maxCostUsd} -> { jobId }
  #   deepspace integrations invoke fal/get-result {request_id}                  -> { status, output, costUsd }
  # maxCostUsd is a hold; the run is charged fal's actual cost.
  class Client
    CLI = ENV.fetch("DEEPSPACE_CLI", "deepspace").freeze
    RATE_LIMITED = /\b429\b|rate limit/i

    attr_reader :logger

    def initialize(logger: Logger.new($stderr), poll_interval: 6, timeout: 1200, max_cost_usd: Float(ENV.fetch("MAX_COST_USD", 3)))
      @logger = logger
      @poll_interval = poll_interval
      @timeout = timeout
      @max_cost_usd = max_cost_usd
    end

    # Submit + poll + fetch result. Returns [request_id, result_hash].
    def run(endpoint_id, input)
      require_relative "../workflow/approval"
      Workflow::Approval.new.check!
      FileUtils.mkdir_p("output/requests")
      # Local files count by their bytes, so a regenerated file at the same path makes a new request.
      fingerprint = Digest::SHA256.hexdigest(JSON.generate([endpoint_id, local_files(input) { |path| "sha256:#{Digest::SHA256.file(path).hexdigest}" }]))
      receipt = "output/requests/#{fingerprint}.json"
      File.open("#{receipt}.lock", File::CREAT | File::RDWR) do |lock|
        lock.flock(File::LOCK_EX)
        if File.exist?(receipt) && ENV["NEW_REQUEST"] != "1"
          submission = JSON.parse(File.read(receipt))
        else
          submission = submit(endpoint_id, input)
          File.write("#{receipt}.tmp", JSON.pretty_generate(submission))
          File.rename("#{receipt}.tmp", receipt)
        end
        request_id = submission.fetch("request_id")
        logger.info("[fal] #{endpoint_id} request_id=#{request_id}; receipt=#{receipt}")
        return [request_id, wait(request_id)]
      end
    end

    # Re-fetch a completed request's output.
    def result(_endpoint_id, request_id) = wait(request_id)

    def submit(endpoint_id, input)
      data = invoke("fal/run-model", model_id: endpoint_id, input: local_files(input) { |path| "data:#{Media.mime_type(path)};base64,#{[File.binread(path)].pack("m0")}" }, maxCostUsd: @max_cost_usd)
      { "request_id" => data.fetch("jobId"), "endpoint_id" => endpoint_id }
    end

    # Poll until the run completes (bounded by timeout); returns the model output. A timeout keeps the receipt,
    # so rerunning the task resumes this job instead of paying for a new one.
    def wait(request_id)
      started = Time.now
      loop do
        data = invoke("fal/get-result", request_id: request_id)
        case data["status"]
        when "COMPLETED"
          logger.info("[fal]   completed, cost $#{data["costUsd"]}") if data["costUsd"]
          return data["output"] || data["result"] || {}
        when "FAILED", "ERROR", "CANCELLED"
          raise Error, "fal job #{data["status"].downcase}: #{data["error"]}"
        when "IN_QUEUE"
          logger.info("[fal]   queued")
        end
        raise Error, "#{request_id} still running after #{@timeout}s; rerun the task to resume it (no new request is made)" if Time.now - started > @timeout
        sleep @poll_interval
      end
    end

    # Make a local file usable as a *_url input. Returns a file:// reference that #submit sends inline as a
    # data URI; WAV/AIFF audio is first encoded to MP3 (cached by bytes) to keep request bodies small.
    def upload(path, content_type: Media.mime_type(path))
      path = File.expand_path(path)
      return "file://#{path}" unless content_type.start_with?("audio/") && !content_type.include?("mpeg")
      FileUtils.mkdir_p("output/uploads")
      mp3 = File.expand_path("output/uploads/#{Digest::SHA256.file(path).hexdigest}.mp3")
      unless File.file?(mp3) && ENV["REFRESH_UPLOAD"] != "1"
        out, status = Open3.capture2e("ffmpeg", "-y", "-v", "error", "-i", path, "-c:a", "libmp3lame", "-b:a", "192k", mp3)
        raise Error, "MP3 encode failed for #{path}: #{out}" unless status.success?
      end
      "file://#{mp3}"
    end

    # Download a provider URL to a local path.
    def download(url, path)
      File.open(path, "wb") do |f|
        streamer = ->(chunk, _remaining, _total) { f.write(chunk) }
        resp = Excon.get(url, response_block: streamer, middlewares: Excon.defaults[:middlewares] + [Excon::Middleware::RedirectFollower])
        raise RequestError.new(resp.status, "download #{url}") unless resp.status == 200
      end
      logger.info("[fal] downloaded #{url} -> #{path}")
      path
    end

    # One DeepSpace integration call; the JSON body goes over stdin so large inline media fit. Only an explicit
    # rate-limit refusal is retried; any other error (including a CLI timeout or "fetch failed") is raised, never resubmitted.
    def invoke(target, body)
      8.times do |attempt|
        out, err, status = Open3.capture3(CLI, "integrations", "invoke", target, "--json", "-y", "-f", "-", stdin_data: JSON.generate(body))
        reply = begin
          JSON.parse(out)
        rescue JSON::ParserError
          raise RequestError.new(status.exitstatus, "#{target}: #{out[-500..] || out} #{err[-500..] || err}".strip)
        end
        return reply.fetch("data", {}) if reply["ok"]
        raise RequestError.new(reply["code"], reply["error"]) unless reply["error"].to_s.match?(RATE_LIMITED)
        logger.info("[fal]   rate limited; retrying #{target}")
        sleep [10 * (attempt + 1), 60].min
      end
      raise RequestError.new("rate_limited", "#{target} still rate limited after retries")
    end

    private

    # Replace every file:// reference in the input with the block's value for its path.
    def local_files(value, &block)
      case value
      when Hash then value.to_h { |k, v| [k, local_files(v, &block)] }
      when Array then value.map { |v| local_files(v, &block) }
      when %r{\Afile://(.+)\z} then yield Regexp.last_match(1)
      else value
      end
    end
  end
end
