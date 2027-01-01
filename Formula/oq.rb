class Oq < Formula
  desc "Agent-first CLI for querying Org-mode files with deterministic output"
  homepage "https://github.com/s-kostyaev/oq"
  version "1.1.2"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/oq/releases/download/v#{version}/oq-v#{version}-darwin-arm64.tar.gz"
      sha256 "da2ed6cf7cfc9d3c1be1e47230d2fb6f6a8a996ee20109022de4ce093beb68ea"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/oq/releases/download/v#{version}/oq-v#{version}-linux-x86_64.tar.gz"
      sha256 "29d243c22e1cd8e5843b3e777b90df30fde78ab118671c1d695a8fd0e4e51288"
    end
  end

  def install
    bin.install "oq"
    pkgshare.install Dir["share/oq/*"] if Dir.exist?("share/oq")
  end

  def caveats
    <<~EOS
      The bundled agent skill is installed at:
        #{pkgshare}/skills/oq
    EOS
  end

  test do
    (testpath/"sample.org").write("* Hello\nBody\n")
    assert_match "Hello", shell_output("#{bin}/oq #{testpath}/sample.org '.headings'")
  end
end
