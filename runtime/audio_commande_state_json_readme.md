为了避免隔0.1s扫描一次，给出一次反应，这个json用于保存已经执行过的命令版本，如果audio_command.json不被重新写。就不会有新的循环鬼畜触发。
每一次重写，我们给每一次触发一个唯一的ID。
* {
    "command_id": "audio-0002",
    "audio": {
      "clip_name": "hello",
      "backend": "system"
    }
* }

  连续两次 hello 会有不同 ID：

  audio-0001 → hello
  audio-0002 → hello
