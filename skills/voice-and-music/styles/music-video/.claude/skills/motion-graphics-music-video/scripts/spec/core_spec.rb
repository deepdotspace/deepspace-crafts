require_relative "spec_helper"
RSpec.describe "Skill contracts and Ruby entry", :core do
  it "loads valid metadata and resolves every bundled Markdown reference" do
    skill = File.read(File.join(SKILL, "SKILL.md"))
    front = YAML.safe_load(skill.split("---", 3)[1])
    expect(front.fetch("name")).to eq("motion-graphics-music-video")
    expect(front.fetch("description").length).to be > 30
    Dir[File.join(SKILL, "**", "*.md")].reject { |p| p.include?("node_modules") || p.include?("/tmp/") }.each do |path|
      File.read(path).scan(/\[[^\]]*\]\(([^)]+)\)/).flatten.each do |target|
        next if target.start_with?("https:", "http:", "#")
        expect(File.exist?(File.expand_path(target.split("#").first, File.dirname(path)))).to be(true), "Broken reference #{target} in #{path}"
      end
    end
  end
  it "shows help without credentials and lists executable tasks" do
    out, err, status = cli("--help")
    expect(status.exitstatus).to eq(0), err
    expect(out).to include("--project", "Exit:")
    out, err, status = cli("-T")
    expect(status.exitstatus).to eq(0), err
    expect(out).to include("gen:ref_base", "media:mouth", "vfx:render", "test")
  end
  it "rejects incomplete intake without prompting or overwriting an existing project" do
    _, _, status = cli("init")
    expect(status.exitstatus).to eq(2)
    File.write(file("song.wav"), "fixture"); File.write(file("brief.md"), "Dancing robot")
    dir = file("project")
    out, err, status = cli("init", "--project", dir, "--song", file("song.wav"), "--prompt-file", file("brief.md"))
    expect(status.exitstatus).to eq(0), err
    expect(JSON.parse(out)["project"]).to eq(dir)
    expect(File.read(File.join(dir, "docs/BRIEF.md"))).to eq("Dancing robot")
    _, _, status = cli("init", "--project", dir, "--song", file("song.wav"), "--prompt-file", file("brief.md"))
    expect(status.exitstatus).to eq(2)
  end
  it "executes shell arguments literally, including spaces and shell metacharacters" do
    dangerous = "a path; $(touch SHOULD_NOT_EXIST) `x`"
    out = Media::Shell.new.run(RbConfig.ruby, "-e", "print ARGV.fetch(0)", dangerous, quiet: true)
    expect(out).to eq(dangerous)
    expect(File.exist?("SHOULD_NOT_EXIST")).to be(false)
  end
  it "surfaces a backend failure" do
    expect { Media::Shell.new.run(RbConfig.ruby, "-e", "STDERR.puts 'fixture failure'; exit 9", quiet: true) }.to raise_error(Media::CommandError, /fixture failure/)
  end
  it "invalidates approval when the creative plan changes" do
    with_workspace do
      expect { Workflow::Approval.new.check! }.to raise_error(/approval missing/)
      approve
      expect(Workflow::Approval.new.check!).to be(true)
      File.write("docs/PLAN.md", "Different cast and story")
      expect { Workflow::Approval.new.check! }.to raise_error(/Plan changed/)
    end
  end
  it "reads and records UTF-8 approval files independently of the locale" do
    with_workspace do
      approve
      File.write("docs/PLAN.md", "Bloom — 音楽", encoding: "UTF-8")
      note = "Approve wave 2 — café / 音楽"
      Workflow::Approval.new.record!(note)
      script = <<~RUBY
        # encoding: UTF-8
        require #{File.join(RT, "lib/workflow/approval").inspect}
        abort "Expected US-ASCII" unless Encoding.default_external == Encoding::US_ASCII
        approval = Workflow::Approval.new
        approval.check!
        approval.record!(#{note.inspect})
        approval.check!
      RUBY
      _, err, status = Open3.capture3({"LC_ALL" => "C", "LANG" => "C"}, RbConfig.ruby, "-EUS-ASCII", "-e", script)
      expect(status.success?).to be(true), err
      expect(JSON.parse(File.read("config/approval.json", encoding: "UTF-8"))["user_approval"]).to eq(note)
    end
  end
  it "allocates reviewed dependency waves 2,4,8,10,10 and resumes an active wave" do
    with_workspace do
      FileUtils.mkdir_p("config")
      jobs = 34.times.map { |i| {id: "j#{i}", run: "r#{i}", state: "pending", depends: []} }
      json("config/production.json", wave: 0, jobs: jobs)
      waves = Workflow::Waves.new
      File.write("review.md", "Reviewed fixture output")
      [2, 4, 8, 10, 10].each do |count|
        result = waves.next!
        expect(result[:jobs].size).to eq(count)
        expect(waves.next![:jobs]).to eq(result[:jobs])
        result[:jobs].each { |j| waves.accept!(j["id"], "review.md") }
      end
      expect(waves.next![:complete]).to be(true)
    end
  end
  it "waits for dependencies, prevents shared run ownership and detects cycles" do
    with_workspace do
      FileUtils.mkdir_p("config")
      json("config/production.json", jobs: [{id: "a", run: "shared"}, {id: "b", run: "shared"}, {id: "c", depends: ["a"]}])
      result = Workflow::Waves.new.next!
      expect(result[:jobs].map { |j| j["id"] }).to eq(["a"])
      json("config/production.json", jobs: [{id: "a", depends: ["b"]}, {id: "b", depends: ["a"]}])
      expect { Workflow::Waves.new.next! }.to raise_error(/No jobs ready/)
    end
  end
  it "refuses noncontiguous section assembly before touching media" do
    stub_const("Pipeline::GENERATIONS", {
      "test-a" => {steps: [], **Pipeline.section(0, 24)},
      "test-b" => {steps: [], **Pipeline.section(25, 24)}
    })
    expect { Toolkit::Operations.new.preview(file("out.mp4"), %w[test-a test-b]) }.to raise_error(/Noncontiguous/)
  end
end

RSpec.describe "Fal (through DeepSpace) and model contracts", :core do
  def cli_reply(data) = [JSON.generate(ok: true, data: data), "", double(exitstatus: 0)]
  it "sends local files inline as data URIs, encoding WAV to cached MP3, and downloads real response bytes" do
    with_workspace do
      File.write("image.png", "test image bytes")
      ff.run("ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1", "tone.wav")
      client = Fal::Client.new
      expect(client.upload("image.png")).to eq("file://#{File.expand_path("image.png")}")
      mp3 = client.upload("tone.wav")
      expect(mp3).to match(%r{\Afile://.*output/uploads/\h{64}\.mp3\z})
      expect(client.upload("tone.wav")).to eq(mp3)
      sent = nil
      allow(Open3).to receive(:capture3) { |*_, stdin_data:| sent = JSON.parse(stdin_data); cli_reply(jobId: "job-1") }
      client.submit("test/model", {image_url: client.upload("image.png"), nested: [{audio_url: mp3}]})
      expect(sent["input"]["image_url"]).to eq("data:image/png;base64,#{["test image bytes"].pack("m0")}")
      expect(sent["input"]["nested"][0]["audio_url"]).to start_with("data:audio/mpeg;base64,")
      Excon.defaults[:mock] = true
      Excon.stub({method: :get, host:"cdn.test"},{status:200,body:"downloaded bytes"})
      client.download("https://cdn.test/file","download.png")
      expect(File.read("download.png")).to eq("downloaded bytes")
    end
  end
  it "keeps the receipt after a polling interruption and recovers without another submission" do
    with_workspace do
      approve
      client = Fal::Client.new
      expect(client).to receive(:submit).once.and_return({"request_id"=>"resume-1"})
      allow(client).to receive(:wait).and_raise(Fal::Error,"timeout")
      expect { client.run("test/endpoint",{prompt:"once"}) }.to raise_error(Fal::Error,/timeout/)
      allow(client).to receive(:wait).with("resume-1").and_return({"ok"=>true})
      expect(client.run("test/endpoint",{prompt:"once"})).to eq(["resume-1",{"ok"=>true}])
    end
  end
  it "submits through fal/run-model, polls fal/get-result and resumes identical paid requests without resubmitting" do
    with_workspace do
      approve
      submitted = []
      allow(Open3).to receive(:capture3) do |cli, _integrations, _invoke, target, *flags, stdin_data:|
        expect(flags).to eq(["--json", "-y", "-f", "-"])
        body = JSON.parse(stdin_data)
        if target == "fal/run-model"
          submitted << body
          cli_reply(jobId: "job-1")
        else
          expect(body).to eq("request_id" => "job-1")
          cli_reply(status: "COMPLETED", output: {images: [{url: "https://cdn.test/image.png"}]}, costUsd: 0.1)
        end
      end
      client = Fal::Client.new(poll_interval: 0)
      2.times { expect(Fal::Models::GptImage26.new(client: client).generate(prompt: "fixture").request_id).to eq("job-1") }
      expect(submitted.size).to eq(1)
      expect(submitted.first).to include("model_id" => "openai/gpt-image-2.6/sunburst/text-to-image", "maxCostUsd" => 3.0)
      expect(submitted.first["input"]).to include("quality" => "high", "reasoning_effort" => "high", "output_format" => "png")
      expect(Dir["output/requests/*.json"].size).to eq(1)
    end
  end
  it "makes a new request when a local input file changes at the same path, and resumes when it does not" do
    with_workspace do
      approve
      client = Fal::Client.new
      submitted = []
      allow(client).to receive(:submit) { |_, input| submitted << input; {"request_id" => "job-#{submitted.size}"} }
      allow(client).to receive(:wait) { |id| {"id" => id} }
      File.write("song.mp3", "first song")
      input = {target_audio_url: client.upload("song.mp3")}
      expect(client.run("minimax/h3-max/image-to-video", input).first).to eq("job-1")
      expect(client.run("minimax/h3-max/image-to-video", input).first).to eq("job-1")
      File.write("song.mp3", "regenerated song")
      expect(client.run("minimax/h3-max/image-to-video", input).first).to eq("job-2")
      expect(submitted.size).to eq(2)
    end
  end
  it "treats CANCELLED as final and stops polling at the timeout without resubmitting" do
    with_workspace do
      approve
      client = Fal::Client.new(poll_interval: 0)
      allow(client).to receive(:invoke).with("fal/get-result", anything).and_return({"status" => "CANCELLED"})
      expect { client.wait("job-1") }.to raise_error(Fal::Error, /cancelled/)
      slow = Fal::Client.new(poll_interval: 0, timeout: 0)
      expect(slow).to receive(:submit).once.and_return({"request_id" => "slow-1"})
      allow(slow).to receive(:invoke).with("fal/get-result", anything).and_return({"status" => "IN_PROGRESS"})
      2.times { expect { slow.run("test/model", {prompt: "x"}) }.to raise_error(Fal::Error, /rerun the task to resume/) }
    end
  end
  it "retries only explicit rate limits and raises other DeepSpace errors without resubmitting" do
    client = Fal::Client.new(poll_interval: 0)
    allow(client).to receive(:sleep)
    reply = ->(error) { [JSON.generate(ok: false, error: error), "", double(exitstatus: 1)] }
    calls = 0
    replies = [reply.("fal API error 429: Too Many Requests"), cli_reply(jobId: "after-retry")]
    allow(Open3).to receive(:capture3) { calls += 1; replies.shift }
    expect(client.invoke("fal/run-model", {})).to eq("jobId" => "after-retry")
    expect(calls).to eq(2)
    ["hold too low", "fetch failed"].each do |error|
      calls = 0
      allow(Open3).to receive(:capture3) { calls += 1; reply.(error) }
      expect { client.invoke("fal/run-model", {}) }.to raise_error(Fal::RequestError, /#{error}/)
      expect(calls).to eq(1)
    end
  end
  it "validates endpoint inputs against a saved schema before submission" do
    with_workspace do
      path = Fal::OpenAPI.spec_path(Fal::Models::H3MaxImageToVideo.endpoint)
      json(path, components: {schemas: {Input: {required: ["prompt"], properties: {prompt: {type: "string"}, resolution: {enum: ["1080P"]}}}}})
      client = double("no network")
      expect(client).not_to receive(:run)
      expect { Fal::Models::H3MaxImageToVideo.new(client: client).animate(prompt: "x", image_url: "https://test/image", duration: 5, resolution: "bad") }.to raise_error(ArgumentError)
    end
  end
  it "surfaces terminal queue errors and never calls a paid endpoint before approval" do
    with_workspace do
      client = Fal::Client.new(poll_interval: 0)
      expect(client).not_to receive(:submit)
      expect { client.run("test/model", {}) }.to raise_error(/approval missing/)
      allow(client).to receive(:invoke).and_return({"status" => "FAILED", "error" => "generation rejected"})
      expect { client.wait("job-1") }.to raise_error(Fal::Error, /generation rejected/)
    end
  end
end
