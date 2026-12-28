class Ixprobe < Formula
  desc "CDP-backed browser inspection and UI verification CLI for AI agents"
  homepage "https://github.com/s-kostyaev/ixprobe"
  version "0.3.1"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/ixprobe/releases/download/v#{version}/ixprobe-v#{version}-darwin-arm64.tar.gz"
      sha256 "58bcf73c53cc22adcd303f6b5675d70818a7d3ba7b5a129035cf668d9d35d2ce"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/ixprobe/releases/download/v#{version}/ixprobe-v#{version}-linux-x86_64.tar.gz"
      sha256 "00147290ad92cc522608fe40d1b52c71c3f241f7559aef28ea6ccc3cb5308a4e"
    end
  end

  def install
    bin.install "bin/ixprobe"
    pkgshare.install Dir["share/ixprobe/*"] if Dir.exist?("share/ixprobe")
  end

  def caveats
    <<~EOS
      The bundled agent skill is installed at:
        #{pkgshare}/skills/ixprobe

      Requires a local Chrome or Chromium browser (Chrome, Chromium, Chrome for
      Testing, Brave, or Edge).
    EOS
  end

  test do
    assert_match '"name":"ixprobe"', shell_output("#{bin}/ixprobe about")
  end
end
