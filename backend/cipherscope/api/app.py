"""FastAPI HTTP API and static frontend host for CipherScope."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from cipherscope import __version__
from cipherscope.analysis.detector import detect_input
from cipherscope.analysis.magic import run_magic
from cipherscope.analysis.stats import analyze_text
from cipherscope.core.limits import DEFAULT_MAGIC_TIMEOUT_MS, MAX_UPLOAD_BYTES
from cipherscope.core.registry import initialize_registry
from cipherscope.core.types import DataPayload, OperationError
from cipherscope.files.inspector import inspect_file
from cipherscope.files.stego import analyze_stego
from cipherscope.pipeline.engine import run_pipeline
from cipherscope.storage.db import StorageDB


def _repo_root() -> Path:
    # backend/cipherscope/api/app.py -> repo root
    return Path(__file__).resolve().parents[3]


def _payload_from_request(input_text: str, input_base64: str) -> DataPayload:
    if input_base64:
        return DataPayload.from_base64(input_base64)
    return DataPayload.from_text(input_text)


class StepModel(BaseModel):
    op_id: str
    params: dict[str, Any] = Field(default_factory=dict)
    enabled: bool = True
    breakpoint: bool = False


class PipelineRequest(BaseModel):
    input_text: str = ""
    input_base64: str = ""
    steps: list[StepModel] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    input_text: str = ""
    input_base64: str = ""
    language: str = "auto"


class MagicRequest(BaseModel):
    input_text: str = ""
    input_base64: str = ""
    max_results: int = Field(default=12, ge=1, le=50)
    timeout_ms: int = Field(default=DEFAULT_MAGIC_TIMEOUT_MS, ge=200, le=15000)
    depth: int = Field(default=2, ge=1, le=3)
    language: str = "auto"


class ExperimentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    input_text: str = ""
    input_base64: str = ""
    recipe: list[dict[str, Any]] = Field(default_factory=list)
    output_preview: str = ""
    notes: str = ""
    tags: str = ""


class ExperimentUpdate(BaseModel):
    title: str | None = None
    notes: str | None = None
    tags: str | None = None


class RecipeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str = ""
    recipe: list[dict[str, Any]] = Field(default_factory=list)


def create_app(db_path: Path | None = None) -> FastAPI:
    reg = initialize_registry()
    db = StorageDB(db_path=db_path)

    app = FastAPI(
        title="CipherScope API",
        version=__version__,
        description="Extensible cryptanalysis framework API powering the CyberChef-style workbench.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": __version__,
            "operations_count": len(reg.list_all()),
            "plugins": reg.plugin_report,
        }

    @app.get("/api/operations")
    def get_operations() -> dict[str, Any]:
        return {
            "operations": reg.to_metadata_list(),
            "plugins": reg.plugin_report,
        }

    @app.post("/api/plugins/reload")
    def reload_plugins() -> dict[str, Any]:
        initialize_registry(force_reload_plugins=True)
        return {
            "operations": reg.to_metadata_list(),
            "plugins": reg.plugin_report,
        }

    @app.post("/api/pipeline/run")
    def api_run_pipeline(req: PipelineRequest) -> dict[str, Any]:
        try:
            payload = _payload_from_request(req.input_text, req.input_base64)
            return run_pipeline(payload, [s.model_dump() for s in req.steps])
        except OperationError as exc:
            raise HTTPException(status_code=400, detail={"message": exc.message, "code": exc.code}) from exc

    @app.post("/api/analyze")
    def api_analyze(req: AnalyzeRequest) -> dict[str, Any]:
        try:
            payload = _payload_from_request(req.input_text, req.input_base64)
            return {
                "detections": detect_input(payload),
                "stats": analyze_text(payload, language=req.language),
            }
        except OperationError as exc:
            raise HTTPException(status_code=400, detail={"message": exc.message, "code": exc.code}) from exc

    @app.post("/api/magic")
    def api_magic(req: MagicRequest) -> dict[str, Any]:
        try:
            payload = _payload_from_request(req.input_text, req.input_base64)
            return run_magic(
                payload,
                max_results=req.max_results,
                timeout_ms=req.timeout_ms,
                depth=req.depth,
                language=req.language,
            )
        except OperationError as exc:
            raise HTTPException(status_code=400, detail={"message": exc.message, "code": exc.code}) from exc

    @app.post("/api/files/inspect")
    async def api_inspect_file(
        file: UploadFile = File(...),
        min_string_len: int = Form(4),
        hex_bytes: int = Form(2048),
    ) -> dict[str, Any]:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        try:
            return inspect_file(
                data,
                filename=file.filename or "upload.bin",
                min_string_len=min_string_len,
                hex_bytes=hex_bytes,
            )
        except OperationError as exc:
            raise HTTPException(status_code=400, detail={"message": exc.message, "code": exc.code}) from exc

    @app.post("/api/files/stego")
    async def api_stego_file(
        file: UploadFile = File(...),
        channels: str = Form("RGB"),
        bit_plane: int = Form(0),
        plane_channel: str = Form("R"),
        max_bytes: int = Form(512),
        include_planes: bool = Form(True),
    ) -> dict[str, Any]:
        data = await file.read(MAX_UPLOAD_BYTES + 1)
        try:
            return analyze_stego(
                data,
                filename=file.filename or "upload.bin",
                channels=channels,
                bit_plane=bit_plane,
                plane_channel=plane_channel,
                max_bytes=max_bytes,
                include_planes=include_planes,
            )
        except OperationError as exc:
            raise HTTPException(status_code=400, detail={"message": exc.message, "code": exc.code}) from exc

    # --- Experiments ---

    @app.get("/api/experiments")
    def api_list_experiments(search: str = Query(default=""), limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
        return {"experiments": db.list_experiments(search=search, limit=limit)}

    @app.post("/api/experiments")
    def api_create_experiment(body: ExperimentCreate) -> dict[str, Any]:
        return db.create_experiment(
            title=body.title,
            recipe=body.recipe,
            input_text=body.input_text,
            input_base64=body.input_base64,
            output_preview=body.output_preview,
            notes=body.notes,
            tags=body.tags,
        )

    @app.patch("/api/experiments/{exp_id}")
    def api_update_experiment(exp_id: int, body: ExperimentUpdate) -> dict[str, Any]:
        updated = db.update_experiment(exp_id, title=body.title, notes=body.notes, tags=body.tags)
        if updated is None:
            raise HTTPException(status_code=404, detail="Experiment not found.")
        return updated

    @app.delete("/api/experiments/{exp_id}")
    def api_delete_experiment(exp_id: int) -> dict[str, Any]:
        if not db.delete_experiment(exp_id):
            raise HTTPException(status_code=404, detail="Experiment not found.")
        return {"deleted": True, "id": exp_id}

    # --- Recipes ---

    @app.get("/api/recipes")
    def api_list_recipes(limit: int = Query(default=100, ge=1, le=500)) -> dict[str, Any]:
        return {"recipes": db.list_recipes(limit=limit)}

    @app.post("/api/recipes")
    def api_create_recipe(body: RecipeCreate) -> dict[str, Any]:
        return db.create_recipe(name=body.name, recipe=body.recipe, description=body.description)

    @app.delete("/api/recipes/{recipe_id}")
    def api_delete_recipe(recipe_id: int) -> dict[str, Any]:
        if not db.delete_recipe(recipe_id):
            raise HTTPException(status_code=404, detail="Recipe not found.")
        return {"deleted": True, "id": recipe_id}

    # --- Static Frontend Hosting (with strict path-traversal containment) ---
    dist_dir = (_repo_root() / "frontend" / "dist").resolve()
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str):
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found.")
            if full_path:
                try:
                    candidate = (dist_dir / full_path).resolve()
                    if candidate.is_relative_to(dist_dir) and candidate.is_file():
                        return FileResponse(str(candidate))
                except (OSError, ValueError):
                    pass
            return FileResponse(str(dist_dir / "index.html"))

    return app


app = create_app()
