class Sandwalk < Formula
  desc "Deterministic source-grounded research harness (sandwalk + swq) for AI agents"
  homepage "https://github.com/s-kostyaev/sandwalk"
  version "0.11.1"
  license "MIT"

  depends_on "jq"
  depends_on "pandoc"
  uses_from_macos "sqlite"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/sandwalk/releases/download/v#{version}/sandwalk-v#{version}-darwin-arm64.tar.gz"
      sha256 "94657b5150f78d119856df253c7a17f60c80e9495abda5418291f96981daa4a5"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/sandwalk/releases/download/v#{version}/sandwalk-v#{version}-linux-x86_64.tar.gz"
      sha256 "3f717ac9e0d19a092a51d4f6af9d7eb4c2b9b5293d6547eee57c6f3176134e3d"
    end
  end

  def install
    bin.install Dir["bin/*"]
    pkgshare.install Dir["share/sandwalk/*"] if Dir.exist?("share/sandwalk")
  end

  def caveats
    <<~EOS
      The bundled agent skills (deep-research, swq) are installed at:
        #{pkgshare}/skills

      Optional runtime tools for additional adapters:
        - Web search: Docker (managed SearXNG), ddgr, or Exa/Tavily/Serper API keys
        - JS/authenticated pages: ixprobe + Chrome/Chromium
        - Rich documents (PDF/Office): docling (or xberg), poppler (pdftoppm), LibreOffice
        - Local search & YouTube: ugrep, qmd, yt-dlp
    EOS
  end

  test do
    assert_match '"name":"sandwalk"', shell_output("#{bin}/sandwalk about")
    assert_match version.to_s, shell_output("#{bin}/swq version")
  end
end
