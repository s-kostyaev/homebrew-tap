class Texiq < Formula
  desc "Agent-first CLI for deterministic, structure-first querying of GNU Info manuals"
  homepage "https://github.com/s-kostyaev/texiq"
  version "1.2.1"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/texiq/releases/download/v#{version}/texiq-macos-arm64.tar.gz"
      sha256 "81a5e6ebd9952c7c06d0d55e747136c8117569837cd2cb61dfecc7a8c83d5258"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/texiq/releases/download/v#{version}/texiq-linux-x86_64.tar.gz"
      sha256 "d0a985096f81c0dd5dfaeb2c9a8eeae5a1e79fb3860bd3fb2d94365be569fe26"
    end
  end

  def install
    bin.install "texiq"
    pkgshare.install Dir["share/texiq/*"] if Dir.exist?("share/texiq")
  end

  def caveats
    <<~EOS
      The bundled agent skill is installed at:
        #{pkgshare}/skills/texiq
    EOS
  end

  test do
    assert_match "texiq", shell_output("#{bin}/texiq --help")
  end
end
