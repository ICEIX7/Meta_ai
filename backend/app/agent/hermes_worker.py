"""Private one-shot Hermes planner. No model credentials or native tools."""
import contextlib
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit


def main():
    request = json.loads(sys.stdin.buffer.read(150001))
    endpoint = urlsplit(request['base_url'])
    if endpoint.hostname != '127.0.0.1' or endpoint.scheme != 'http' or not endpoint.port:
        raise ValueError('Hermes requires the NIVA loopback model relay')
    source = Path(request['source']).resolve(strict=True)
    sys.path.insert(0, str(source))

    def audit(event, args):
        if event == 'socket.connect':
            address = args[1]
            if not isinstance(address, tuple) or address[:2] != ('127.0.0.1', endpoint.port):
                raise PermissionError('Hermes may only contact the NIVA model relay')
        if event in {'subprocess.Popen', 'os.system', 'os.exec', 'os.posix_spawn'}:
            raise PermissionError('Hermes native execution is disabled')
    sys.addaudithook(audit)
    with contextlib.redirect_stdout(sys.stderr):
        from run_agent import AIAgent
        agent = AIAgent(
            model='niva-hermes-planner', provider='custom', api_mode='chat_completions',
            base_url=request['base_url'], api_key=request['token'],
            enabled_toolsets=[], max_iterations=1, max_tokens=1800,
            quiet_mode=True, save_trajectories=False, skip_context_files=True,
            skip_memory=True, skip_background_review=True, load_soul_identity=False,
            fallback_model={}, side_agent=True, run_budget_seconds=40,
        )
        try:
            if agent.tools or agent.valid_tool_names:
                raise PermissionError('Hermes unexpectedly exposed native tools')
            if request.get('probe'):
                result = {'ready': True, 'native_tools': 0}
            else:
                output = agent.run_conversation(request['prompt'], system_message=request['system'])
                if output.get('error') or output.get('completed') is False:
                    raise ValueError('Hermes did not finish a planning response')
                answer = output.get('final_response')
                if not isinstance(answer, str) or len(answer) > 64000:
                    raise ValueError('Invalid Hermes response')
                result = {'plan': answer, 'native_tools': 0}
        finally:
            agent.close()
    print(json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(json.dumps({'error': type(exc).__name__}), flush=True)
        sys.exit(1)
