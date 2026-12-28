class Ixtty < Formula
  desc "libvterm-backed PTY and TUI inspection CLI for AI agents"
  homepage "https://github.com/s-kostyaev/ixtty"
  version "0.1.1"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/ixtty/releases/download/v#{version}/ixtty-v#{version}-darwin-arm64.tar.gz"
      sha256 "43d721984c20ebf8b83a2b0f54d9e3d6e5bca90cd187f35e6fd84b1430f3cf25"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/ixtty/releases/download/v#{version}/ixtty-v#{version}-linux-x86_64.tar.gz"
      sha256 "c5c9d72860154965d2efb425cb18e283ad349de70f29f5b307796d6cf56e35f8"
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
