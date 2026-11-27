import asyncio
import json
import argparse
from uuid import uuid4
from app.config import Settings
from app.gateway import Gateway, Turn, current_turn
from app.workflow import run_turn

async def main():
    parser = argparse.ArgumentParser(description='Interactive travel workflow; CLI state lives in this process.')
    parser.add_argument('--variant', choices=['guarded', 'baseline'])
    args = parser.parse_args()
    cfg = Settings.load()
    cfg.check_live()
    sid, history, state = str(uuid4()), [], {}
    print('Mode:', cfg.mode, '| Type quit to exit. CLI history is not persisted.')
    async with Gateway(cfg) as gateway:
        while True:
            message = await asyncio.to_thread(input, '你: ')
            if message.strip().lower() in {'quit', 'exit'}:
                break
            if not message.strip():
                continue
            turn = Turn(sid, cfg.max_tool_calls)
            token = current_turn.set(turn)
            try:
                selection = None
                if message.startswith('选择') and state.get('pending'):
                    try:
                        role = next(iter(state['pending']))
                        candidate = state['pending'][role][int(message.removeprefix('选择'))-1]
                        selection = {'role': role, 'candidate_id': candidate['id']}
                    except (ValueError, IndexError):
                        print('请输入有效候选序号，例如：选择1')
                        continue
                response = await asyncio.wait_for(run_turn(cfg,gateway,history,message,state,selection,
                    variant=args.variant or cfg.engine), cfg.chat_timeout)
                state = response['state']
                content = response['content']
                print('助手:', content)
                print('工具:', ','.join(t['tool'] for t in turn.traces) or '无')
                print('状态:', response['status'], '| 状态版本:', state.get('revision', 0))
                if state.get('pending'):
                    print('使用“选择1”等命令确认首个待确认地点的候选。')
                for f in turn.files:
                    print('CLI导出文件位于:', cfg.data_dir / 'exports' / sid / (f['file_id']+'.md'))
                history.append({'message': message, 'response': {'content': content}})
            except Exception as exc:
                print('处理失败:', type(exc).__name__, '；请检查配置。')
            finally:
                current_turn.reset(token)

asyncio.run(main())
