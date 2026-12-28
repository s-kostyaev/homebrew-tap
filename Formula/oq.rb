class Oq < Formula
  desc "Agent-first CLI for querying Org-mode files with deterministic output"
  homepage "https://github.com/s-kostyaev/oq"
  version "1.1.2"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/oq/releases/download/v#{version}/oq-v#{version}-darwin-arm64.tar.gz"
      sha256 "5b2e8d1b664fa666c9d014e0e888795db57a55e7cb6daed62fd4fb6a25c40408"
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
