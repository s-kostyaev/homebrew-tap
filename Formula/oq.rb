class Oq < Formula
  desc "Agent-first CLI for querying Org-mode files with deterministic output"
  homepage "https://github.com/s-kostyaev/oq"
  version "1.1.1"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/oq/releases/download/v#{version}/oq-v#{version}-darwin-arm64.tar.gz"
      sha256 "fbc56e3a31cdd7a5210d114a591a433698b5c205d4fab797bc5d7784f15297a6"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/oq/releases/download/v#{version}/oq-v#{version}-linux-x86_64.tar.gz"
      sha256 "b0d6262ad5846fe58853bcf83ce86301fc37799a78479d406e926c621580e8e9"
    end
  end

  def install
    bin.install "oq"
  end

  test do
    (testpath/"sample.org").write("* Hello\nBody\n")
    assert_match "Hello", shell_output("#{bin}/oq #{testpath}/sample.org '.headings'")
  end
end
