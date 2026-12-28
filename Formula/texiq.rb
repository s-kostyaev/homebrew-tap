class Texiq < Formula
  desc "Agent-first CLI for deterministic, structure-first querying of GNU Info manuals"
  homepage "https://github.com/s-kostyaev/texiq"
  version "1.2.0"
  license "MIT"

  on_macos do
    on_arm do
      url "https://github.com/s-kostyaev/texiq/releases/download/v#{version}/texiq-macos-arm64.tar.gz"
      sha256 "5374e63739e9e3b52ac46e00fc52d13a9a9216df0e3e3ddb9b1d3726c564eb72"
    end
  end

  on_linux do
    on_intel do
      url "https://github.com/s-kostyaev/texiq/releases/download/v#{version}/texiq-linux-x86_64.tar.gz"
      sha256 "f8fb98267e652bafe2a52daf0ff138ade7c3092e0a7b6da8d1f2aac4d18ccb35"
    end
  end

  def install
    bin.install "texiq"
  end

  test do
    assert_match "texiq", shell_output("#{bin}/texiq --help")
  end
end
