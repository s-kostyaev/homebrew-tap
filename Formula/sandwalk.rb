class Sandwalk < Formula
  desc "Deterministic source-grounded research harness (sandwalk + swq) for AI agents"
  homepage "https://github.com/s-kostyaev/sandwalk"
  version "0.10.2"
  license "MIT"

  depends_on "jq"
  depends_on "pandoc"
  uses_from_macos "sqlite"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/sandwalk/releases/download/v#{version}/sandwalk-v#{version}-darwin-arm64.tar.gz"
      sha256 "5813631b28c70f31a106c581225b06fece82aa619d2d0a5346de1e36f3d85800"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/sandwalk/releases/download/v#{version}/sandwalk-v#{version}-linux-x86_64.tar.gz"
      sha256 "7af2a96245ac43c1960dfe494397542ae6c3e65d130192d68d5785f19d49a665"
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
