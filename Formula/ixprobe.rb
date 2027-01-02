class Ixprobe < Formula
  desc "CDP-backed browser inspection and UI verification CLI for AI agents"
  homepage "https://github.com/s-kostyaev/ixprobe"
  version "0.3.2"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/ixprobe/releases/download/v#{version}/ixprobe-v#{version}-darwin-arm64.tar.gz"
      sha256 "0e8474c5f824a0b2798c8b8929d4dcfd1892f3a56755f2563b05325e4df79d5b"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/ixprobe/releases/download/v#{version}/ixprobe-v#{version}-linux-x86_64.tar.gz"
      sha256 "c061756ffec953ab7472d603e8a493c3da9c5a8d0695789c57409f38cb434a1e"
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
