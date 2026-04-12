#!/usr/bin/env python
"""
兵棋推演启动脚本

使用方法:
    python run_wargame.py                           # 使用默认配置运行
    python run_wargame.py --rounds 5                # 限制最大回合数
    python run_wargame.py --model deepseek-chat     # 使用指定模型
    python run_wargame.py --battlefield path/to/data.json  # 使用指定战场数据
    python run_wargame.py --quiet                   # 安静模式

环境变量（通过 .env 文件或系统环境配置）:
    OPENAI_API_KEY: API 密钥
    OPENAI_BASE_URL: API 基础 URL（如 DeepSeek: https://api.deepseek.com）
"""

import argparse
import sys
from pathlib import Path

# 添加项目路径
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

# 程序启动时载入环境变量
from dotenv import load_dotenv
load_dotenv()

from agents.wargame_orchestrator import WargameOrchestrator


def main():
    parser = argparse.ArgumentParser(
        description="兵棋推演启动脚本",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--battlefield", "-b",
        type=str,
        default="tests/data/battlefield_data_2.json",
        help="战场数据文件路径 (默认: tests/data/battlefield_data_2.json)"
    )
    
    parser.add_argument(
        "--rounds", "-r",
        type=int,
        default=None,
        help="最大回合数限制 (默认: 使用战场配置)"
    )
    
    parser.add_argument(
        "--model", "-m",
        type=str,
        default="deepseek-chat",
        help="模型 ID (默认: deepseek-chat)，base_url 和 api_key 从环境变量读取"
    )
    
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="wargame_history.json",
        help="推演历史输出文件 (默认: wargame_history.json)"
    )
    
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="安静模式，减少输出"
    )
    
    parser.add_argument(
        "--state-dir", "-s",
        type=str,
        default="wargame_states",
        help="回合状态 JSON 输出目录 (默认: wargame_states)，设为空则禁用"
    )
    
    args = parser.parse_args()
    
    # 检查战场数据文件
    battlefield_path = Path(args.battlefield)
    if not battlefield_path.is_absolute():
        battlefield_path = project_root / battlefield_path
    
    if not battlefield_path.exists():
        print(f"错误: 战场数据文件不存在: {battlefield_path}")
        sys.exit(1)
    
    print("=" * 60)
    print("兵棋推演系统")
    print("=" * 60)
    print(f"战场数据: {battlefield_path}")
    print(f"模型: {args.model}")
    if args.rounds:
        print(f"回合限制: {args.rounds}")
    if args.state_dir:
        state_dir = project_root / args.state_dir
        state_dir.mkdir(parents=True, exist_ok=True)
        print(f"回合状态输出: {state_dir}")
    print("=" * 60)
    print()
    
    try:
        # 创建编排器
        orchestrator = WargameOrchestrator(
            battlefield_path=str(battlefield_path),
            model_id=args.model,
            verbose=not args.quiet,
            state_dir=args.state_dir or None,
        )
        
        # 运行推演
        result = orchestrator.run_simulation(max_rounds=args.rounds)
        
        # 保存历史
        orchestrator.save_history(args.output)
        
        # 输出结果摘要
        print("\n" + "=" * 60)
        print("推演结果摘要")
        print("=" * 60)
        print(f"胜负: {result['winner']}")
        print(f"最终回合: {result['final_round']}")
        print(f"进攻方得分: {result['attacker_score']}/{result['victory_threshold']}")
        print(f"占领得分点: {result['captured_score_points']}")
        print(f"历史记录条数: {result['history_length']}")
        print("=" * 60)
        
    except KeyboardInterrupt:
        print("\n推演被用户中断")
        sys.exit(0)
    except Exception as e:
        print(f"\n推演出错: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
