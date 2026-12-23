"""Full-screen CyberChef-inspired Terminal UI (TUI) built with Textual and Rich."""

from __future__ import annotations

from typing import Any

from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import (
    Button,
    DataTable,
    Footer,
    Header,
    Input,
    Label,
    OptionList,
    Select,
    Static,
    Switch,
    TabbedContent,
    TabPane,
    TextArea,
)
from textual.widgets.option_list import Option

from cipherscope.analysis.detector import detect_input
from cipherscope.analysis.magic import run_magic
from cipherscope.analysis.stats import analyze_text
from cipherscope.core.registry import initialize_registry
from cipherscope.core.types import DataPayload, OperationCategory, OperationSpec
from cipherscope.files.inspector import format_hex_dump
from cipherscope.pipeline.engine import run_pipeline
from cipherscope.storage.db import StorageDB

CAT_SHORT: dict[OperationCategory, tuple[str, str]] = {
    OperationCategory.ENCODER: ("ENC", "cyan"),
    OperationCategory.CIPHER_CLASSIC: ("CLS", "dodger_blue1"),
    OperationCategory.CIPHER_ADVANCED: ("ADV", "medium_purple1"),
    OperationCategory.CIPHER_MODERN: ("MOD", "deep_sky_blue1"),
    OperationCategory.HASH: ("HSH", "grey70"),
    OperationCategory.LIBER_PRIMUS: ("LP ", "gold1"),
    OperationCategory.UTILITY: ("UTL", "spring_green2"),
    OperationCategory.PLUGIN: ("PLG", "orchid1"),
}

TUI_SAMPLES: list[tuple[str, str, list[dict[str, Any]]]] = [
    (
        "Caesar EN (Shift 3)",
        "Wkh txlfn eurzq ira mxpsv ryhu wkh odcb grj. Zhofrph slojulp wr FlskhuVfrsh.",
        [{"op_id": "caesar", "params": {"mode": "decrypt", "shift": 3, "alphabet": "EN", "custom_alphabet": ""}, "enabled": True, "breakpoint": False}],
    ),
    (
        "Caesar RU (Сдвиг 3)",
        "Тулезх, плу! Ахс тусезунг ылчуг Щзкгув е угдсъзп тусфхугрфхез.",
        [{"op_id": "caesar", "params": {"mode": "decrypt", "shift": 3, "alphabet": "RU", "custom_alphabet": ""}, "enabled": True, "breakpoint": False}],
    ),
    (
        "Layered Base64 -> XOR(0x42)",
        "ASsyKicwESEtMidiLiM7JzAnJmIyNzg4Lidj",
        [
            {"op_id": "base64_decode", "params": {"url_safe": False, "lenient": True}, "enabled": True, "breakpoint": False},
            {"op_id": "xor", "params": {"key": "42", "key_format": "hex", "input_format": "raw", "output_format": "raw"}, "enabled": True, "breakpoint": False},
        ],
    ),
    (
        "Liber Primus Runes -> Latin",
        "ᚹᛖᛚᚳᚩᛗᛖ•ᚹᛖᛚᚳᚩᛗᛖ•ᛈᛁᛚᚷᚱᛁᛗ•ᛏᚩ•ᚦᛖ•ᚷᚱᛖᚪᛏ•ᛂᚩᚢᚱᚾᛖᚣ",
        [{"op_id": "lp_runes_to_latin", "params": {"word_sep": " ", "custom_table": ""}, "enabled": True, "breakpoint": False}],
    ),
    (
        "Vigenere (Key: CICADA)",
        "YMNCRMG XKLJRKU VO WHG OTEDT LWWRQEA WH WLSFWO AQD VZWTK",
        [{"op_id": "vigenere", "params": {"mode": "decrypt", "key": "CICADA", "alphabet": "EN", "custom_alphabet": ""}, "enabled": True, "breakpoint": False}],
    ),
    (
        "Enigma M3 (BDZGO -> AAAAA)",
        "BDZGO",
        [{"op_id": "enigma", "params": {"rotor_left": "I", "rotor_middle": "II", "rotor_right": "III", "reflector": "B", "positions": "AAA", "rings": "AAA", "plugboard": "", "keep_nonalpha": True}, "enabled": True, "breakpoint": False}],
    ),
]


class CipherScopeTUI(App[None]):
    """CyberChef-inspired 3-pane cryptanalysis workbench for the terminal."""

    TITLE = "CipherScope — Terminal Workbench"
    SUB_TITLE = "F5 Bake · F2 Magic · F3 Analyze · F4 Samples · F6 Save · Ctrl+L RU/EN"

    CSS = """
    Screen {
        background: #0a0e14;
        color: #e6edf6;
    }
    Header {
        background: #101620;
        color: #e6edf6;
        border-bottom: tall #1f2b3d;
    }
    Footer {
        background: #101620;
    }
    #workbench {
        height: 1fr;
        width: 1fr;
    }
    .pane {
        height: 1fr;
        background: #101620;
        border: round #233044;
        padding: 0 1;
    }
    .pane:focus-within {
        border: round #38bdf8;
    }
    #ops-col {
        width: 34;
    }
    #recipe-col {
        width: 42;
    }
    #io-col {
        width: 1fr;
    }
    .pane-title {
        text-style: bold;
        color: #7dd3fc;
        padding: 0 0 1 0;
    }
    #ops-search {
        margin-bottom: 1;
        background: #0a0e14;
        border: tall #233044;
    }
    #ops-list {
        height: 1fr;
        background: #0a0e14;
        border: tall #1c2636;
    }
    #recipe-list {
        height: 11;
        background: #0a0e14;
        border: tall #1c2636;
    }
    #step-actions {
        height: 3;
        margin-top: 1;
    }
    #step-actions Button {
        min-width: 6;
        margin-right: 1;
    }
    #param-editor {
        height: 1fr;
        background: #0d131c;
        border: tall #1c2636;
        padding: 0 1;
        margin-top: 1;
    }
    .param-label {
        color: #94a3b8;
        margin-top: 1;
    }
    #recipe-footer {
        height: 3;
        margin-top: 1;
    }
    #recipe-footer Button {
        margin-right: 1;
    }
    #input-box {
        height: 40%;
        background: #0a0e14;
        border: tall #233044;
    }
    #output-tabs {
        height: 1fr;
        margin-top: 1;
    }
    #output-text, #hex-text {
        height: 1fr;
        background: #0a0e14;
        border: tall #1c2636;
    }
    #analysis-view {
        height: 1fr;
        background: #0a0e14;
        padding: 1;
    }
    DataTable {
        height: 1fr;
        background: #0a0e14;
    }
    #telemetry-bar {
        height: 1;
        background: #0d131c;
        color: #94a3b8;
        padding: 0 1;
    }
    """

    BINDINGS = [
        Binding("f5", "bake", "Bake", show=True),
        Binding("f2", "magic", "Magic", show=True),
        Binding("f3", "analyze", "Analyze", show=True),
        Binding("f4", "cycle_sample", "Sample", show=True),
        Binding("f6", "save_experiment", "Save Exp", show=True),
        Binding("f7", "swap_io", "Out→In", show=True),
        Binding("ctrl+l", "toggle_lang", "RU/EN", show=True),
        Binding("ctrl+r", "clear_recipe", "Clear", show=True),
        Binding("ctrl+q", "quit", "Quit", show=True),
    ]

    def __init__(self, initial_text: str | None = None) -> None:
        super().__init__()
        self.reg = initialize_registry()
        self.db = StorageDB()
        self.lang = "ru"
        self.sample_idx = 0
        self.operations: list[OperationSpec] = self.reg.list_all()
        self.filtered_ops: list[OperationSpec] = list(self.operations)
        self.recipe: list[dict[str, Any]] = list(TUI_SAMPLES[0][2]) if initial_text is None else []
        self.selected_step_idx: int = 0 if self.recipe else -1
        self.initial_input = initial_text if initial_text is not None else TUI_SAMPLES[0][1]
        self.last_output_text: str = ""
        self.magic_candidates: list[dict[str, Any]] = []
        self._rebuilding_params = False
        self._param_gen = 0

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Horizontal(id="workbench"):
            with Vertical(id="ops-col", classes="pane"):
                yield Label("ОПЕРАЦИИ (Enter — добавить)", id="ops-title", classes="pane-title")
                yield Input(placeholder="Поиск алгоритма...", id="ops-search")
                yield OptionList(id="ops-list")

            with Vertical(id="recipe-col", classes="pane"):
                yield Label("ЦЕПОЧКА / RECIPE", id="recipe-title", classes="pane-title")
                yield OptionList(id="recipe-list")
                with Horizontal(id="step-actions"):
                    yield Button("↑", id="btn-up", variant="default")
                    yield Button("↓", id="btn-down", variant="default")
                    yield Button("Вкл", id="btn-toggle", variant="primary")
                    yield Button("✕", id="btn-del", variant="error")
                yield VerticalScroll(id="param-editor")
                with Horizontal(id="recipe-footer"):
                    yield Button("▶ Bake", id="btn-bake", variant="primary")
                    yield Button("✨ Magic", id="btn-magic", variant="warning")
                    yield Button("Сброс", id="btn-clear", variant="default")

            with Vertical(id="io-col", classes="pane"):
                yield Label("ВВОД / INPUT", id="input-title", classes="pane-title")
                yield TextArea(self.initial_input, id="input-box")
                with TabbedContent(id="output-tabs"):
                    with TabPane("Output", id="tab-output"):
                        yield TextArea("", id="output-text", read_only=True)
                    with TabPane("Hex", id="tab-hex"):
                        yield TextArea("", id="hex-text", read_only=True)
                    with TabPane("Steps", id="tab-steps"):
                        yield DataTable(id="steps-table")
                    with TabPane("Analysis", id="tab-analysis"):
                        with VerticalScroll(id="analysis-view"):
                            yield Static("", id="analysis-content")
                    with TabPane("Magic (Enter → Apply)", id="tab-magic"):
                        yield DataTable(id="magic-table")
                    with TabPane("History", id="tab-history"):
                        yield DataTable(id="history-table")
        yield Static("", id="telemetry-bar")
        yield Footer()

    def on_mount(self) -> None:
        steps_tbl = self.query_one("#steps-table", DataTable)
        steps_tbl.cursor_type = "row"
        steps_tbl.add_columns("#", "Operation", "Status", "Bytes", "Time (ms)", "Preview")

        magic_tbl = self.query_one("#magic-table", DataTable)
        magic_tbl.cursor_type = "row"
        magic_tbl.add_columns("#", "Conf", "Lang", "Hypothesis", "Decrypted Preview")

        hist_tbl = self.query_one("#history-table", DataTable)
        hist_tbl.cursor_type = "row"
        hist_tbl.add_columns("ID", "Created", "Title", "Steps", "Preview")

        self._refresh_ops_list("")
        self._refresh_recipe_list()
        self._rebuild_param_editor()
        self._refresh_history_table()
        self.action_bake()

    def _op_label(self, op: OperationSpec) -> Text:
        tag, color = CAT_SHORT.get(op.category, ("OP ", "white"))
        title = op.name_ru if self.lang == "ru" else op.name
        txt = Text()
        txt.append(f"[{tag}] ", style=f"bold {color}")
        txt.append(title, style="#e6edf6")
        return txt

    def _refresh_ops_list(self, query: str) -> None:
        q = query.strip().lower()
        if not q:
            self.filtered_ops = list(self.operations)
        else:
            self.filtered_ops = [
                op
                for op in self.operations
                if q in op.name.lower()
                or q in op.name_ru.lower()
                or q in op.id.lower()
                or any(q in t.lower() for t in op.tags)
            ]
        ol = self.query_one("#ops-list", OptionList)
        ol.clear_options()
        for op in self.filtered_ops:
            ol.add_option(Option(self._op_label(op), id=op.id))

    def _refresh_recipe_list(self) -> None:
        rl = self.query_one("#recipe-list", OptionList)
        rl.clear_options()
        for idx, step in enumerate(self.recipe):
            spec = self.reg.get(step["op_id"]) if self.reg.has(step["op_id"]) else None
            name = (spec.name_ru if self.lang == "ru" else spec.name) if spec else step["op_id"]
            enabled = step.get("enabled", True)
            summary = ", ".join(f"{k}={v}" for k, v in list(step.get("params", {}).items())[:2] if v != "")
            t_line = Text()
            t_line.append(f"{idx + 1:02d}. ", style="bold #38bdf8" if enabled else "dim")
            t_line.append("● " if enabled else "○ ", style="spring_green2" if enabled else "grey50")
            t_line.append(name, style="bold #e6edf6" if enabled else "strike grey50")
            if summary:
                t_line.append(f" ({summary[:24]})", style="#94a3b8")
            rl.add_option(Option(t_line, id=f"step-{idx}"))

        if self.recipe:
            self.selected_step_idx = max(0, min(self.selected_step_idx, len(self.recipe) - 1))
            rl.highlighted = self.selected_step_idx
        else:
            self.selected_step_idx = -1

    def _rebuild_param_editor(self) -> None:
        self._rebuilding_params = True
        self._param_gen += 1
        gen = self._param_gen
        container = self.query_one("#param-editor", VerticalScroll)
        container.remove_children()
        if not (0 <= self.selected_step_idx < len(self.recipe)):
            container.mount(Label("Выберите операцию слева (Enter), чтобы добавить шаг.", classes="param-label"))
            self._rebuilding_params = False
            return

        step = self.recipe[self.selected_step_idx]
        if not self.reg.has(step["op_id"]):
            self._rebuilding_params = False
            return
        spec = self.reg.get(step["op_id"])
        title = spec.name_ru if self.lang == "ru" else spec.name
        container.mount(Label(f"Параметры #{self.selected_step_idx + 1}: {title}", classes="pane-title"))

        if not spec.params:
            container.mount(Label("У этой операции нет настраиваемых параметров.", classes="param-label"))
        for p in spec.params:
            val = step["params"].get(p.name, p.default)
            lbl = p.label_ru if self.lang == "ru" else p.label
            container.mount(Label(lbl, classes="param-label"))
            wid_id = f"param-{gen}-{p.name}"
            if p.type == "boolean":
                container.mount(Switch(value=bool(val), name=p.name, id=wid_id))
            elif p.type == "select" and p.options:
                opts = [(o["label"], o["value"]) for o in p.options]
                cur = str(val) if any(o["value"] == str(val) for o in p.options) else str(p.default)
                container.mount(Select(opts, value=cur, allow_blank=False, name=p.name, id=wid_id))
            else:
                container.mount(Input(value=str(val if val is not None else ""), placeholder=p.placeholder, name=p.name, id=wid_id))
        self._rebuilding_params = False

    def _current_input_text(self) -> str:
        return self.query_one("#input-box", TextArea).text

    @on(Input.Changed, "#ops-search")
    def _on_ops_search(self, event: Input.Changed) -> None:
        self._refresh_ops_list(event.value)

    @on(OptionList.OptionSelected, "#ops-list")
    def _on_op_picked(self, event: OptionList.OptionSelected) -> None:
        op_id = event.option.id
        if not op_id or not self.reg.has(op_id):
            return
        spec = self.reg.get(op_id)
        defaults = {p.name: p.default for p in spec.params}
        self.recipe.append({"op_id": spec.id, "params": defaults, "enabled": True, "breakpoint": False})
        self.selected_step_idx = len(self.recipe) - 1
        self._refresh_recipe_list()
        self._rebuild_param_editor()
        self.action_bake()

    @on(OptionList.OptionHighlighted, "#recipe-list")
    def _on_recipe_highlight(self, event: OptionList.OptionHighlighted) -> None:
        if event.option_index != self.selected_step_idx:
            self.selected_step_idx = event.option_index
            self._rebuild_param_editor()

    @on(Input.Changed)
    def _on_param_input_changed(self, event: Input.Changed) -> None:
        if self._rebuilding_params or not event.input.id or not event.input.id.startswith("param-") or not event.input.name:
            return
        if not (0 <= self.selected_step_idx < len(self.recipe)):
            return
        pname = event.input.name
        step = self.recipe[self.selected_step_idx]
        spec = self.reg.get(step["op_id"])
        pspec = next((p for p in spec.params if p.name == pname), None)
        if pspec and pspec.type == "number":
            try:
                step["params"][pname] = int(event.value)
            except ValueError:
                return
        else:
            step["params"][pname] = event.value
        self._refresh_recipe_list()
        self.action_bake()

    @on(Select.Changed)
    def _on_param_select_changed(self, event: Select.Changed) -> None:
        if self._rebuilding_params or not event.select.id or not event.select.id.startswith("param-") or not event.select.name:
            return
        if not (0 <= self.selected_step_idx < len(self.recipe)):
            return
        pname = event.select.name
        self.recipe[self.selected_step_idx]["params"][pname] = str(event.value)
        self._refresh_recipe_list()
        self.action_bake()

    @on(Switch.Changed)
    def _on_param_switch_changed(self, event: Switch.Changed) -> None:
        if self._rebuilding_params or not event.switch.id or not event.switch.id.startswith("param-") or not event.switch.name:
            return
        if not (0 <= self.selected_step_idx < len(self.recipe)):
            return
        pname = event.switch.name
        self.recipe[self.selected_step_idx]["params"][pname] = bool(event.value)
        self._refresh_recipe_list()
        self.action_bake()

    @on(TextArea.Changed, "#input-box")
    def _on_input_changed(self) -> None:
        self.action_bake()

    @on(Button.Pressed, "#btn-bake")
    def _btn_bake(self) -> None:
        self.action_bake()

    @on(Button.Pressed, "#btn-magic")
    def _btn_magic(self) -> None:
        self.action_magic()

    @on(Button.Pressed, "#btn-clear")
    def _btn_clear(self) -> None:
        self.action_clear_recipe()

    @on(Button.Pressed, "#btn-up")
    def _btn_up(self) -> None:
        i = self.selected_step_idx
        if i > 0:
            self.recipe[i - 1], self.recipe[i] = self.recipe[i], self.recipe[i - 1]
            self.selected_step_idx = i - 1
            self._refresh_recipe_list()
            self._rebuild_param_editor()
            self.action_bake()

    @on(Button.Pressed, "#btn-down")
    def _btn_down(self) -> None:
        i = self.selected_step_idx
        if 0 <= i < len(self.recipe) - 1:
            self.recipe[i + 1], self.recipe[i] = self.recipe[i], self.recipe[i + 1]
            self.selected_step_idx = i + 1
            self._refresh_recipe_list()
            self._rebuild_param_editor()
            self.action_bake()

    @on(Button.Pressed, "#btn-toggle")
    def _btn_toggle(self) -> None:
        i = self.selected_step_idx
        if 0 <= i < len(self.recipe):
            self.recipe[i]["enabled"] = not self.recipe[i].get("enabled", True)
            self._refresh_recipe_list()
            self.action_bake()

    @on(Button.Pressed, "#btn-del")
    def _btn_del(self) -> None:
        i = self.selected_step_idx
        if 0 <= i < len(self.recipe):
            self.recipe.pop(i)
            self._refresh_recipe_list()
            self._rebuild_param_editor()
            self.action_bake()

    @on(DataTable.RowSelected, "#magic-table")
    def _on_magic_row_selected(self, event: DataTable.RowSelected) -> None:
        idx = event.cursor_row
        if 0 <= idx < len(self.magic_candidates):
            cand = self.magic_candidates[idx]
            new_steps: list[dict[str, Any]] = []
            for r in cand["recipe"]:
                spec = self.reg.get(r["op_id"])
                params = {p.name: p.default for p in spec.params}
                params.update(r.get("params") or {})
                new_steps.append({"op_id": spec.id, "params": params, "enabled": True, "breakpoint": False})
            self.recipe = new_steps
            self.selected_step_idx = 0 if self.recipe else -1
            self._refresh_recipe_list()
            self._rebuild_param_editor()
            self.action_bake()
            self.query_one("#output-tabs", TabbedContent).active = "tab-output"
            self.notify(f"Applied recipe: {cand['description']}")

    @on(DataTable.RowSelected, "#history-table")
    def _on_history_row_selected(self, event: DataTable.RowSelected) -> None:
        exps = self.db.list_experiments(limit=50)
        idx = event.cursor_row
        if 0 <= idx < len(exps):
            exp = exps[idx]
            self.query_one("#input-box", TextArea).load_text(exp["input_text"])
            self.recipe = [
                {
                    "op_id": s["op_id"],
                    "params": dict(s.get("params") or {}),
                    "enabled": bool(s.get("enabled", True)),
                    "breakpoint": bool(s.get("breakpoint", False)),
                }
                for s in exp["recipe"]
            ]
            self.selected_step_idx = 0 if self.recipe else -1
            self._refresh_recipe_list()
            self._rebuild_param_editor()
            self.action_bake()
            self.query_one("#output-tabs", TabbedContent).active = "tab-output"
            self.notify(f"Loaded experiment: {exp['title']}")

    def action_bake(self) -> None:
        raw_text = self._current_input_text()
        payload = DataPayload.from_text(raw_text)
        res = run_pipeline(payload, self.recipe)
        out = res["output"]
        self.last_output_text = out["text"]

        out_area = self.query_one("#output-text", TextArea)
        if res["errors"]:
            err = res["errors"][0]
            out_area.load_text(f"[ERROR @ Step #{err['index'] + 1} ({err['op_id']})]\n{err['message']}\n\n{out['text']}")
        else:
            out_area.load_text(out["text"])

        out_bytes = DataPayload.from_base64(out["base64"]).raw if out["base64"] else out["text"].encode("utf-8", errors="replace")
        self.query_one("#hex-text", TextArea).load_text(format_hex_dump(out_bytes, max_bytes=4096) or "00000000  (empty)")

        steps_tbl = self.query_one("#steps-table", DataTable)
        steps_tbl.clear()
        for st in res["steps"]:
            steps_tbl.add_row(
                str(st["index"] + 1),
                st["name"],
                st["status"].upper(),
                str(st["byte_length"]),
                f"{st['elapsed_ms']:.2f}",
                (st["error"] or st["preview"]).replace("\n", " ")[:70],
            )

        stats = analyze_text(payload)
        self._render_analysis(payload, stats)

        status_err = f" · ERROR: {res['errors'][0]['message']}" if res["errors"] else ""
        self.query_one("#telemetry-bar", Static).update(
            f" CipherScope TUI [{self.lang.upper()}]  │  In: {len(raw_text)} chars ({len(payload.raw)} B)  │  "
            f"Entropy: {stats['entropy_bytes']:.3f} b/B  │  IC: {stats['ic_en']:.4f}  │  "
            f"Steps: {len(self.recipe)} ({res['elapsed_ms']:.2f} ms){status_err}"
        )

    def _render_analysis(self, payload: DataPayload, stats: dict[str, Any]) -> None:
        detections = detect_input(payload)
        grid = Table.grid(expand=True, padding=(0, 2))
        grid.add_column(ratio=1)
        grid.add_column(ratio=1)

        m_tbl = Table(title="Signal Telemetry", expand=True, border_style="#233044")
        m_tbl.add_column("Metric", style="#94a3b8")
        m_tbl.add_column("Value", justify="right", style="bold #38bdf8")
        m_tbl.add_row("Detected Language", stats["language"])
        m_tbl.add_row("Shannon Entropy", f"{stats['entropy_bytes']:.4f} bits/byte")
        m_tbl.add_row("IC (EN / RU)", f"{stats['ic_en']:.4f} / {stats['ic_ru']:.4f}")
        m_tbl.add_row("Chi-Squared (EN)", f"{stats['chi_sq_en']:.1f}" if stats["chi_sq_en"] is not None else "—")
        m_tbl.add_row("Chi-Squared (RU)", f"{stats['chi_sq_ru']:.1f}" if stats["chi_sq_ru"] is not None else "—")

        d_tbl = Table(title="Heuristic Detections", expand=True, border_style="#233044")
        d_tbl.add_column("Format / Cipher", style="bold #e6edf6")
        d_tbl.add_column("Conf", justify="right", style="gold1")
        if not detections:
            d_tbl.add_row("No strong signature", "—")
        for d in detections[:5]:
            lbl = d["label_ru"] if self.lang == "ru" else d["label"]
            d_tbl.add_row(lbl, f"{int(d['confidence'] * 100)}%")

        grid.add_row(m_tbl, d_tbl)

        f_tbl = Table(title=f"Frequency Profile ({stats['language']})", expand=True, border_style="#233044")
        f_tbl.add_column("Ch", width=4, style="bold #7dd3fc")
        f_tbl.add_column("Obs %", justify="right", width=7)
        f_tbl.add_column("Ref %", justify="right", width=7, style="#64748b")
        f_tbl.add_column("Distribution", ratio=1)
        top_freqs = sorted(stats["freq_profile"], key=lambda x: x["observed_pct"], reverse=True)[:12]
        max_p = max([p["observed_pct"] for p in top_freqs] + [1.0])
        for pt in top_freqs:
            bars = int((pt["observed_pct"] / max_p) * 26)
            f_tbl.add_row(
                pt["char"],
                f"{pt['observed_pct']:.1f}%",
                f"{pt['expected_pct']:.1f}%",
                "█" * bars,
            )

        out_panel = Table.grid(expand=True, padding=(1, 0))
        out_panel.add_row(grid)
        out_panel.add_row(f_tbl)
        if stats["kasiski"]["key_length_candidates"]:
            cands = ", ".join(
                f"L={c['length']} (IC={c['avg_ic']:.3f}, hits={c['kasiski_hits']})"
                for c in stats["kasiski"]["key_length_candidates"][:5]
            )
            out_panel.add_row(Panel(cands, title="Kasiski + IC Key Lengths", border_style="#233044"))

        self.query_one("#analysis-content", Static).update(out_panel)

    def action_analyze(self) -> None:
        self.action_bake()
        self.query_one("#output-tabs", TabbedContent).active = "tab-analysis"

    def action_magic(self) -> None:
        raw_text = self._current_input_text()
        if not raw_text.strip():
            self.notify("Input is empty.", severity="warning")
            return
        res = run_magic(DataPayload.from_text(raw_text), max_results=12, timeout_ms=3500)
        self.magic_candidates = res["results"]
        tbl = self.query_one("#magic-table", DataTable)
        tbl.clear()
        for idx, item in enumerate(self.magic_candidates, 1):
            desc = item["description_ru"] if self.lang == "ru" else item["description"]
            tbl.add_row(
                str(idx),
                f"{int(item['confidence'] * 100)}%",
                item["language"],
                desc,
                item["output_preview"].replace("\n", " ")[:68],
            )
        self.query_one("#output-tabs", TabbedContent).active = "tab-magic"
        self.notify(f"Magic found {len(self.magic_candidates)} top hypotheses in {res['elapsed_ms']:.0f} ms")

    def action_cycle_sample(self) -> None:
        self.sample_idx = (self.sample_idx + 1) % len(TUI_SAMPLES)
        title, sample_in, sample_steps = TUI_SAMPLES[self.sample_idx]
        self.query_one("#input-box", TextArea).load_text(sample_in)
        self.recipe = [dict(op_id=s["op_id"], params=dict(s["params"]), enabled=True, breakpoint=False) for s in sample_steps]
        self.selected_step_idx = 0 if self.recipe else -1
        self._refresh_recipe_list()
        self._rebuild_param_editor()
        self.action_bake()
        self.notify(f"Sample loaded: {title}")

    def action_save_experiment(self) -> None:
        raw_text = self._current_input_text()
        exp = self.db.create_experiment(
            title=f"TUI Experiment ({len(self.recipe)} steps)",
            recipe=self.recipe,
            input_text=raw_text,
            output_preview=self.last_output_text[:500],
            notes="Saved from CipherScope TUI",
            tags="tui",
        )
        self._refresh_history_table()
        self.notify(f"Saved experiment #{exp['id']} to SQLite")

    def _refresh_history_table(self) -> None:
        tbl = self.query_one("#history-table", DataTable)
        tbl.clear()
        for exp in self.db.list_experiments(limit=50):
            tbl.add_row(
                str(exp["id"]),
                exp["created_at"][:19].replace("T", " "),
                exp["title"][:28],
                str(len(exp["recipe"])),
                exp["output_preview"].replace("\n", " ")[:54],
            )

    def action_swap_io(self) -> None:
        if self.last_output_text:
            self.query_one("#input-box", TextArea).load_text(self.last_output_text)
            self.recipe = []
            self.selected_step_idx = -1
            self._refresh_recipe_list()
            self._rebuild_param_editor()
            self.action_bake()

    def action_toggle_lang(self) -> None:
        self.lang = "en" if self.lang == "ru" else "ru"
        q = self.query_one("#ops-search", Input).value
        self._refresh_ops_list(q)
        self._refresh_recipe_list()
        self._rebuild_param_editor()
        self.action_bake()

    def action_clear_recipe(self) -> None:
        self.recipe = []
        self.selected_step_idx = -1
        self._refresh_recipe_list()
        self._rebuild_param_editor()
        self.action_bake()


def run_tui(initial_text: str | None = None) -> int:
    app = CipherScopeTUI(initial_text=initial_text)
    app.run()
    return 0
