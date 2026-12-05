# ShardRelay · Backblaze Reed–Solomon 复刻与扩展

**复刻声明：**独立 Python 实现复现 [Backblaze/JavaReedSolomon](https://github.com/Backblaze/JavaReedSolomon) 的校验片与已知擦除恢复。与原 Java 程序（提交 `d3c481dc69471e0c47ff6f67f33d53bde941675e`）做了 72 组逐字节对拍。未复制上游代码，不覆盖其完整 API 或示例文件格式。

**新增优化：**跨块交织、CRC 检坏片与整文件 SHA-256 校验。每块 8 数据片 + 4 校验片，连续丢 8 个发送位置时，顺序发送恢复 **9/96**，四块交织恢复 **96/96**；两者发送字节数相同。

[实验报告](evidence/report.html) · [设计与复刻边界](docs/DESIGN.md) · [Java 对拍证据](evidence/upstream.json) · [逐试验数据](evidence/trials.csv)

[![ShardRelay 验证报告](evidence/preview.webp)](evidence/report.html)

## 复跑

需要 Python 3.10+ 和 NumPy。[原版 Java 对拍](docs/DESIGN.md)另需 JDK 17+ 与 Git。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m shardrelay.lab bench build/bench
python docs/report.py build/bench/summary.json build/bench/report.html
```

文件恢复演示：

```sh
python -c "from pathlib import Path; Path('example.bin').write_bytes(bytes(range(256))*200)"
python -m shardrelay.lab pack example.bin demo4 --interleave 4
python -m shardrelay.lab drop-burst demo4/manifest.json demo4/capture.sr lost.sr --start 1 --count 8
python -m shardrelay.lab recover demo4/manifest.json lost.sr restored.bin
```

丢包实验使用离线包记录，不通过 UDP，也不提供加密或认证。恢复失败返回 3，不写出恢复文件。
