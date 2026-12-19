import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from integrations import paper


class PaperDelivery(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name).resolve()
        self.source = self.root / "paper"
        self.source.mkdir()
        self.main = self.source / "main.tex"
        self.out = self.root / "release"
        self.content = r"""\documentclass{article}
\title{A finite quotient}\author{}\date{}
\begin{document}\maketitle
\begin{abstract}A direct count determines the quotient.\end{abstract}
\section{Calculation}\label{sec:q}
\input{proof}
\end{document}"""
        self.main.write_text(self.content)
        (self.source / "proof.tex").write_text(r"The $6/3=2$ quotient in Section~\ref{sec:q} follows by division.")
        (self.source / "private.tex").write_text("Private notes.")
        self.engine = next((e for e in paper.ENGINES if shutil.which(e)), None)

    def build(self):
        if not self.engine:
            self.skipTest("install pdflatex, xelatex or tectonic to exercise real compilation")
        return subprocess.run([sys.executable, str(Path(paper.__file__)), str(self.main),
                               "--out", str(self.out), "--engine", self.engine],
                              capture_output=True, text=True)

    def test_sources_are_scoped_and_unsafe_inputs_fail(self):
        self.assertEqual(set(paper.read_sources(self.main, [])), {"main.tex", "proof.tex"})
        for path in ("../elsewhere.tex", "/etc/passwd", ".notes", "main.pdf"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                paper.read_sources(self.main, [path])
        (self.source / "linked.tex").symlink_to(self.source / "proof.tex")
        with self.assertRaises(ValueError):
            paper.read_sources(self.main, ["linked.tex"])

    def test_nested_placeholders_fail_before_compilation(self):
        (self.source / "proof.tex").write_text(r"\todo{replace this argument}")
        with self.assertRaisesRegex(ValueError, "placeholder"):
            paper.read_sources(self.main, [])

    def test_unused_template_placeholders_are_allowed(self):
        (self.source / "venue.sty").write_text(r"\ProvidesPackage{venue}\newcommand{\todo}[1]{[TODO] #1}")
        self.main.write_text(self.content.replace(r"\title", r"\usepackage{venue}\title"))
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        (self.source / "proof.tex").write_text(r"\todo{unwritten proof}")
        self.out = self.root / "draft"
        self.assertNotEqual(self.build().returncode, 0)
        self.assertFalse(self.out.exists())

    def test_clean_compile_preserves_bytes_and_output_on_retry(self):
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        first = (self.out / "source.zip").read_bytes()
        with ZipFile(self.out / "source.zip") as archive:
            self.assertEqual(archive.namelist(), ["main.tex", "proof.tex"])
            self.assertEqual(archive.read("main.tex"), self.content.encode())
        self.assertEqual(json.loads(result.stdout)["files"], ["main.tex", "proof.tex"])
        self.assertTrue((self.out / "paper.pdf").read_bytes().startswith(b"%PDF"))
        self.assertNotEqual(self.build().returncode, 0)
        self.assertEqual((self.out / "source.zip").read_bytes(), first)
        self.out = self.root / "again"
        self.assertEqual(self.build().returncode, 0)
        self.assertEqual((self.out / "source.zip").read_bytes(), first)
        self.assertEqual(sorted(p.name for p in self.source.iterdir()), ["main.tex", "private.tex", "proof.tex"])

    def test_dormant_input_is_excluded_but_explicit_additions_and_cited_bibliography_survive(self):
        self.main.write_text(self.content.replace(r"\end{document}", r"""
\iffalse\input{private}\fi
\newcommand{\unusedfigure}{\includegraphics{unpublished.png}}
See~\cite{arithmetic}.
\bibliographystyle{plain}\bibliography{references}
\end{document}"""))
        (self.source / "unpublished.png").write_bytes(b"Unused figure")
        (self.source / "references.bib").write_text("@misc{arithmetic,author={A. Author},title={Arithmetic},year={2000}}")
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        with ZipFile(self.out / "source.zip") as archive:
            self.assertEqual(set(archive.namelist()), {"main.tex", "proof.tex", "references.bib"})
        explicit = paper.package(self.main, self.root / "explicit", ["private.tex"], self.engine)
        self.assertEqual(set(explicit["files"]), {"main.tex", "proof.tex", "references.bib", "private.tex"})

    def test_generated_fonts_do_not_use_the_callers_cache(self):
        # A minimal TeX Live generates the TS1 degree symbol on the first run.
        (self.source / "proof.tex").write_text(r"Rotation by 15\textdegree.")
        cache = self.root / "user-cache"
        with patch.dict(os.environ, TEXMFVAR=str(cache), VARTEXFONTS=str(cache / "fonts")):
            result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(cache.exists())
        self.assertEqual(json.loads(result.stdout)["files"], ["main.tex", "proof.tex"])

    def test_compiler_discovered_external_input_is_rejected(self):
        outside = self.root / "outside.tex"
        outside.write_text("An unpublished note.")
        (self.source / "proof.tex").write_text(r"\def\localfile{" + str(outside) + r"}\input{\localfile}")
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.out.exists())

    def test_no_delivery_on_missing_reference_or_figure(self):
        for invalid in (r"See \ref{missing}.", r"\includegraphics{missing-figure}"):
            with self.subTest(invalid=invalid):
                self.main.write_text(self.content.replace(r"\title", r"\usepackage{graphicx}\title"))
                (self.source / "proof.tex").write_text(invalid)
                result = self.build()
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
