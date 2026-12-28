class Ixtty < Formula
  desc "libvterm-backed PTY and TUI inspection CLI for AI agents"
  homepage "https://github.com/s-kostyaev/ixtty"
  version "0.1.0"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/ixtty/releases/download/v#{version}/ixtty-v#{version}-darwin-arm64.tar.gz"
      sha256 "fbf33446fc4b02a97ac6391720b00b26318e36371566acf7d6f9df451d218a20"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/ixtty/releases/download/v#{version}/ixtty-v#{version}-linux-x86_64.tar.gz"
      sha256 "0e4a8f421fb8b33abbafa3066d4f74fb91de8b169d2c91e21410f70ecdd46803"
    end
  end

  def install
    bin.install "bin/ixtty"
    pkgshare.install Dir["share/ixtty/*"] if Dir.exist?("share/ixtty")
  end

  def caveats
    <<~EOS
      The bundled agent skill is installed at:
        #{pkgshare}/skills/ixtty
    EOS
  end

  test do
    assert_match '"ok":true', shell_output("#{bin}/ixtty --version")
  end
end
