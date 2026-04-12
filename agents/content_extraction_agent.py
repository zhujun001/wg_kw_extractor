"""
内容抽取智能体

能力包括：
- 结构化信息抽取（实体、关系、事件、装备参数）
- 非结构化文本分析（主题、关键段落、重要性评分）
- 将关系抽取结果转换为知识图谱三元组（规则逻辑，非 LLM）
"""

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agno.agent import Agent

from .model_config import create_model


DEFAULT_ENTITY_SYNONYMS: Dict[str, List[str]] = {
    "韩国": ["南韩", "南朝鲜", "South Korea", "Republic of Korea", "ROK"],
    "朝鲜": ["北韩", "North Korea", "DPRK"],
    "美国": ["美利坚合众国", "U.S.", "US", "USA", "United States"],
}


CONTENT_EXTRACTION_INSTRUCTIONS = [
    "你是军事文本内容抽取智能体。",
    "你必须从输入文本中抽取结构化信息与非结构化分析结果，并严格输出 JSON（不要输出 markdown 代码块，不要输出解释性文字，不要输出图表等非文本内容）。",
    "",
    "结构化信息抽取要求：",
    "1) 实体识别：人名、地名、部队番号、装备型号",
    "2) 关系抽取：指挥关系、配属关系、协同关系",
    "3) 事件抽取：演习、部署、调动、冲突",
    "4) 装备参数：型号、口径、射程、速度、数量、其他关键技术参数",
    "",
    "非结构化文本分析要求：",
    "1) 主题识别和分类",
    "2) 关键段落提取",
    "3) 重要性评分（0~1）",
    "",
    "输出必须符合下列 JSON 结构：",
    "{",
    '  "structured": {',
    '    "entities": {',
    '      "persons": [{"name": "姓名",  "evidence": "证据"}],',
    '      "locations": [{"name": "地点",  "evidence": "证据"}],',
    '      "units": [{"name": "部队番号", "evidence": "证据"}],',
    '      "equipment_models": [{"name": "装备型号", "evidence": "证据"}]',
    "    },",
    '    "relations": [',
    '      {"relation_type": "command|assignment|coordination", "subject": "主语", "object": "宾语","evidence": "证据"}',
    "    ],",
    '    "events": [',
    '      {"event_type": "exercise|deployment|transfer|conflict", "title": "事件名", "participants": ["实体"], "location": "地点", "time": "时间", "description": "描述"}',
    "    ],",
    '    "equipment_parameters": [',
    '      {"equipment_model": "型号", "parameters": {"range_km": "数值或未知", "speed_kmh": "数值或未知", "caliber_mm": "数值或未知", "count": "数值或未知", "others": "其他参数"}, "evidence": "证据"}',
    "    ]",
    "  },",
    '  "unstructured": {',
    '    "topics": [{"topic": "主题", "category": "分类", "keywords": ["关键词"]}],',
    '    "key_paragraphs": [{"paragraph_id": "p1", "text": "段落内容", "reason": "关键原因", "importance_score": 0.0}],',
    '    "importance_score": 0.0,',
    '    "summary": "简要总结"',
    "  }",
    "}",
    "",
    "注意：",
    "- 置信度与重要性评分范围必须是 0~1。",
    "- 没有信息时返回空列表，不要捏造。",
]


def create_content_extraction_agent(model_id: Optional[str] = None) -> Agent:
    """
    创建内容抽取智能体

    Args:
        model_id: 模型 ID

    Returns:
        配置好的 Agent 实例
    """
    return Agent(
        name="内容抽取智能体",
        model=create_model(model_id=model_id),
        tools=[],
        instructions=CONTENT_EXTRACTION_INSTRUCTIONS,
        markdown=False,
    )


def _extract_json_from_text(text: str) -> Dict[str, Any]:
    """
    从模型输出中提取 JSON 对象。
    支持纯 JSON、```json 包裹、以及混杂文本场景。
    """
    raw = text.strip()

    # 场景1：直接可解析
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass

    # 场景2：markdown 代码块
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", raw, flags=re.DOTALL)
    if fenced:
        return json.loads(fenced.group(1))

    # 场景3：提取首尾大括号之间内容
    start = raw.find("{")
    end = raw.rfind("}")
    if start >= 0 and end > start:
        candidate = raw[start : end + 1]
        return json.loads(candidate)

    raise ValueError("模型输出中未找到有效 JSON。")


def _repair_json_with_llm(raw_output: str, model_id: Optional[str] = None) -> str:
    """
    当模型输出近似 JSON 但语法不合法时，使用一次轻量 LLM 修复为严格 JSON。
    """
    fixer = Agent(
        name="JSON修复器",
        model=create_model(model_id=model_id),
        tools=[],
        markdown=False,
        instructions=[
            "你是 JSON 语法修复助手。",
            "你会收到一段可能接近 JSON 但语法有误的文本。",
            "你的任务是输出一个严格可被 json.loads 解析的 JSON 字符串。",
            "不要添加解释，不要输出 markdown 代码块，只输出 JSON。",
            "尽量保持原始字段和值，不随意删减。",
        ],
    )
    prompt = (
        "请将下面内容修复为严格 JSON：\n\n"
        f"{raw_output}"
    )
    repaired = fixer.run(prompt)
    return str(repaired.content) if hasattr(repaired, "content") and repaired.content is not None else str(repaired)


def _ensure_list(value: Any) -> List[Any]:
    if isinstance(value, list):
        return value
    return []


def _clamp_score(value: Any, default: float = 0.0) -> float:
    try:
        score = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, score))


def _normalize_result(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    兜底补齐输出结构，避免上游模型输出字段不全导致调用方崩溃。
    """
    structured = data.get("structured", {}) if isinstance(data, dict) else {}
    entities = structured.get("entities", {}) if isinstance(structured, dict) else {}
    unstructured = data.get("unstructured", {}) if isinstance(data, dict) else {}

    normalized = {
        "structured": {
            "entities": {
                "persons": _ensure_list(entities.get("persons")),
                "locations": _ensure_list(entities.get("locations")),
                "units": _ensure_list(entities.get("units")),
                "equipment_models": _ensure_list(entities.get("equipment_models")),
            },
            "relations": _ensure_list(structured.get("relations")),
            "events": _ensure_list(structured.get("events")),
            "equipment_parameters": _ensure_list(structured.get("equipment_parameters")),
        },
        "unstructured": {
            "topics": _ensure_list(unstructured.get("topics")),
            "key_paragraphs": _ensure_list(unstructured.get("key_paragraphs")),
            "importance_score": _clamp_score(unstructured.get("importance_score"), default=0.0),
            "summary": str(unstructured.get("summary", "")),
        },
    }
    return normalized


def load_text_from_content_json(
    content_file: str,
    article_index: int = 0,
    text_field: str = "raw_text",
    content_dir: Optional[str] = None,
) -> str:
    """
    从 content 目录下 JSON 文件读取文案文本。

    支持数据结构：
    - {"articles": [{...}, {...}]}
    - {"text": "..."} / {"content": "..."}

    Args:
        content_file: 文件名或路径（建议传如 "1.json"）
        article_index: 当存在 articles 列表时读取第几篇
        text_field: 优先读取的字段名（默认 raw_text）
        content_dir: content 目录，默认 <project_root>/content

    Returns:
        可用于抽取的文本
    """
    base_dir = (
        Path(content_dir)
        if content_dir
        else Path(__file__).resolve().parent.parent / "content"
    )
    file_path = Path(content_file)
    if not file_path.is_absolute():
        file_path = base_dir / content_file

    if not file_path.exists():
        raise FileNotFoundError(f"内容文件不存在: {file_path}")

    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 结构1：聚合新闻 {"articles": [...]}
    if isinstance(data, dict) and isinstance(data.get("articles"), list):
        articles = data["articles"]
        if not articles:
            raise ValueError("articles 为空，无法读取文案。")
        if article_index < 0 or article_index >= len(articles):
            raise IndexError(f"article_index 越界: {article_index}，有效范围 0~{len(articles) - 1}")
        article = articles[article_index]
        if not isinstance(article, dict):
            raise ValueError("articles 元素不是对象，无法读取文案。")
        # 优先 text_field，其次常见文本字段
        candidate_fields = [text_field, "raw_text", "content", "summary", "title"]
        for field in candidate_fields:
            value = article.get(field)
            if isinstance(value, str) and value.strip():
                return value.strip()
        raise ValueError(f"未在 articles[{article_index}] 中找到可用文本字段。")

    # 结构2：普通对象 {"text": "..."} / {"content": "..."}
    if isinstance(data, dict):
        candidate_fields = [text_field, "text", "content", "raw_text", "summary"]
        for field in candidate_fields:
            value = data.get(field)
            if isinstance(value, str) and value.strip():
                return value.strip()

    raise ValueError("JSON 中未找到可用文案文本。")


def relations_to_triples(relations: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    将关系抽取结果转换为知识图谱三元组（规则转换，非 LLM）。

    Args:
        relations: 关系列表

    Returns:
        三元组列表，每项包含 subject / predicate / object
    """
    predicate_mapping = {
        "command": "指挥",
        "assignment": "配属",
        "coordination": "协同",
    }

    triples: List[Dict[str, Any]] = []
    for rel in relations:
        if not isinstance(rel, dict):
            continue
        subject = str(rel.get("subject", "")).strip()
        obj = str(rel.get("object", "")).strip()
        relation_type = str(rel.get("relation_type", "")).strip().lower()
        if not subject or not obj or relation_type not in predicate_mapping:
            continue

        triples.append(
            {
                "subject": subject,
                "predicate": predicate_mapping[relation_type],
                "object": obj,
                "relation_type": relation_type,
                "evidence": str(rel.get("evidence", "")).strip(),
            }
        )
    return triples


def _safe_graph_id(content_file: str) -> str:
    stem = Path(content_file).stem.strip()
    if not stem:
        return "unknown_graph"
    # 保守清洗，避免路径字符污染文件名
    return re.sub(r"[^a-zA-Z0-9_\-\u4e00-\u9fff]+", "_", stem)


def _load_entity_synonym_map(config_path: Optional[str] = None) -> Dict[str, str]:
    """
    加载同义词映射，返回 alias -> canonical。
    """
    mapping: Dict[str, str] = {}

    def _add(canonical: str, alias: str) -> None:
        c = str(canonical).strip()
        a = str(alias).strip()
        if not c or not a:
            return
        mapping[a] = c
        mapping[a.lower()] = c

    for canonical, aliases in DEFAULT_ENTITY_SYNONYMS.items():
        _add(canonical, canonical)
        for alias in aliases:
            _add(canonical, alias)

    if config_path:
        path = Path(config_path)
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                user_data = json.load(f)
            if isinstance(user_data, dict):
                for canonical, aliases in user_data.items():
                    _add(canonical, canonical)
                    if isinstance(aliases, list):
                        for alias in aliases:
                            _add(str(canonical), str(alias))
    return mapping


def _canonicalize_entity(name: str, alias_to_canonical: Dict[str, str]) -> str:
    value = str(name).strip()
    if not value:
        return value
    return alias_to_canonical.get(value) or alias_to_canonical.get(value.lower()) or value


def _build_nodes_from_entities(
    entities: Dict[str, Any],
    alias_to_canonical: Dict[str, str],
) -> List[Dict[str, Any]]:
    type_mapping = {
        "persons": "person",
        "locations": "location",
        "units": "unit",
        "equipment_models": "equipment_model",
    }
    node_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for field, node_type in type_mapping.items():
        items = entities.get(field, [])
        if not isinstance(items, list):
            continue
        for item in items:
            if not isinstance(item, dict):
                continue
            raw_name = str(item.get("name", "")).strip()
            if not raw_name:
                continue
            canonical_name = _canonicalize_entity(raw_name, alias_to_canonical)
            key = (canonical_name, node_type)
            if key not in node_map:
                node_map[key] = {
                    "id": f"{node_type}:{canonical_name}",
                    "name": canonical_name,
                    "type": node_type,
                    "aliases": [],
                    "evidence": str(item.get("evidence", "")).strip(),
                }
            node = node_map[key]
            if raw_name != canonical_name and raw_name not in node["aliases"]:
                node["aliases"].append(raw_name)
            if not node.get("evidence"):
                node["evidence"] = str(item.get("evidence", "")).strip()
    return list(node_map.values())


def build_graph_payload(
    extraction_result: Dict[str, Any],
    source_file: str,
    article_index: int,
    text_field: str,
    synonym_config_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    从抽取结果构建图谱载荷（节点+边+三元组）。
    """
    structured = extraction_result.get("structured", {})
    entities = structured.get("entities", {}) if isinstance(structured, dict) else {}

    alias_to_canonical = _load_entity_synonym_map(config_path=synonym_config_path)

    triples = extraction_result.get("knowledge_graph_triples", [])
    if not isinstance(triples, list):
        triples = []

    nodes = _build_nodes_from_entities(
        entities if isinstance(entities, dict) else {},
        alias_to_canonical=alias_to_canonical,
    )

    normalized_triples: List[Dict[str, Any]] = []
    edges: List[Dict[str, Any]] = []
    for triple in triples:
        if not isinstance(triple, dict):
            continue
        subject = _canonicalize_entity(str(triple.get("subject", "")).strip(), alias_to_canonical)
        predicate = str(triple.get("predicate", "")).strip()
        obj = _canonicalize_entity(str(triple.get("object", "")).strip(), alias_to_canonical)
        if not subject or not predicate or not obj:
            continue
        normalized_triples.append(
            {
                "subject": subject,
                "predicate": predicate,
                "object": obj,
                "relation_type": str(triple.get("relation_type", "")).strip(),
                "evidence": str(triple.get("evidence", "")).strip(),
            }
        )
        edges.append(
            {
                "source": subject,
                "target": obj,
                "predicate": predicate,
                "relation_type": str(triple.get("relation_type", "")).strip(),
                "evidence": str(triple.get("evidence", "")).strip(),
            }
        )

    return {
        "source_file": source_file,
        "article_index": article_index,
        "text_field": text_field,
        "triples": normalized_triples,
        "nodes": nodes,
        "edges": edges,
        "synonym_enabled": True,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def persist_graph_for_content_file(
    extraction_result: Dict[str, Any],
    content_file: str,
    article_index: int = 0,
    text_field: str = "raw_text",
    graph_store_dir: Optional[str] = None,
    synonym_config_path: Optional[str] = None,
) -> str:
    """
    持久化知识图谱（每个 content JSON 文件一张图）。

    存储位置默认：<project_root>/data/knowledge_graphs/<content_file_stem>.graph.json
    """
    graph_dir = (
        Path(graph_store_dir)
        if graph_store_dir
        else Path(__file__).resolve().parent.parent / "data" / "knowledge_graphs"
    )
    graph_dir.mkdir(parents=True, exist_ok=True)

    graph_id = _safe_graph_id(content_file)
    graph_path = graph_dir / f"{graph_id}.graph.json"
    payload = build_graph_payload(
        extraction_result=extraction_result,
        source_file=content_file,
        article_index=article_index,
        text_field=text_field,
        synonym_config_path=synonym_config_path,
    )

    if graph_path.exists():
        with open(graph_path, "r", encoding="utf-8") as f:
            graph_data = json.load(f)
    else:
        graph_data = {
            "graph_id": graph_id,
            "source_file": content_file,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "nodes": [],
            "edges": [],
            "triples": [],
            "snapshots": [],
        }

    def _dedupe_extend(existing: List[Dict[str, Any]], incoming: List[Dict[str, Any]], key_fields: List[str]) -> List[Dict[str, Any]]:
        seen = {tuple(str(item.get(k, "")) for k in key_fields) for item in existing if isinstance(item, dict)}
        for item in incoming:
            if not isinstance(item, dict):
                continue
            key = tuple(str(item.get(k, "")) for k in key_fields)
            if key in seen:
                continue
            seen.add(key)
            existing.append(item)
        return existing

    graph_data["nodes"] = _dedupe_extend(
        graph_data.get("nodes", []),
        payload["nodes"],
        ["id"],
    )
    graph_data["edges"] = _dedupe_extend(
        graph_data.get("edges", []),
        payload["edges"],
        ["source", "predicate", "target"],
    )
    graph_data["triples"] = _dedupe_extend(
        graph_data.get("triples", []),
        payload["triples"],
        ["subject", "predicate", "object"],
    )
    graph_data.setdefault("snapshots", []).append(payload)
    graph_data["updated_at"] = datetime.now(timezone.utc).isoformat()

    with open(graph_path, "w", encoding="utf-8") as f:
        json.dump(graph_data, f, ensure_ascii=False, indent=2)
    return str(graph_path)


def extract_content(
    text: str,
    model_id: Optional[str] = None,
    session_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    执行内容抽取。

    说明：
    - 结构化抽取 + 非结构化分析由 LLM 完成
    - 关系到知识图谱三元组转换由规则逻辑完成

    Args:
        text: 待分析文本
        model_id: 模型 ID
        session_id: 可选会话 ID

    Returns:
        抽取结果，包含 knowledge_graph_triples
    """
    agent = create_content_extraction_agent(model_id=model_id)
    prompt = (
        "请对以下文本执行内容抽取任务，严格按约定 JSON 返回。\n\n"
        f"文本内容：\n{text}"
    )
    parsed: Optional[Dict[str, Any]] = None
    last_error: Optional[Exception] = None

    # 长文本场景下模型偶发输出非严格 JSON，增加重试与修复兜底
    for attempt in range(3):
        attempt_prompt = prompt
        if attempt > 0:
            attempt_prompt += (
                "\n\n注意：你上一次输出包含 JSON 语法错误。"
                "这一次只能输出严格合法 JSON，不要附加任何解释。"
            )
        attempt_session_id = session_id
        if session_id:
            attempt_session_id = f"{session_id}_retry_{attempt}"

        result = agent.run(attempt_prompt, session_id=attempt_session_id)
        output_text = str(result.content) if hasattr(result, "content") and result.content is not None else str(result)
        try:
            parsed = _extract_json_from_text(output_text)
            break
        except Exception as e:
            last_error = e
            try:
                repaired_text = _repair_json_with_llm(output_text, model_id=model_id)
                parsed = _extract_json_from_text(repaired_text)
                break
            except Exception as e2:
                last_error = e2
                continue

    if parsed is None:
        raise ValueError(f"模型输出解析失败：{last_error}")

    normalized = _normalize_result(parsed)
    relations = normalized["structured"]["relations"]
    normalized["knowledge_graph_triples"] = relations_to_triples(relations)
    return normalized
