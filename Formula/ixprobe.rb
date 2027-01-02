class Ixprobe < Formula
  desc "CDP-backed browser inspection and UI verification CLI for AI agents"
  homepage "https://github.com/s-kostyaev/ixprobe"
  version "0.3.3"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/ixprobe/releases/download/v#{version}/ixprobe-v#{version}-darwin-arm64.tar.gz"
      sha256 "000adf583068102ed6df6ac986857f941f325a5d8c1c5a6c94abd6483a7d4738"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/ixprobe/releases/download/v#{version}/ixprobe-v#{version}-linux-x86_64.tar.gz"
      sha256 "737d6b570b70a3d00aa472a1ba7bf889ebe85578e93445895cda37821e8b579b"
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
