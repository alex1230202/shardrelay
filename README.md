# ShardRelay · Backblaze Reed–Solomon 复刻与扩展

**复刻声明：**独立 Python 实现复现 [Backblaze/JavaReedSolomon](https://github.com/Backblaze/JavaReedSolomon) 的系统码校验片和已知擦除恢复行为。固定上游提交 `d3c481dc69471e0c47ff6f67f33d53bde941675e`，实际运行原 Java 程序做 72 组逐字节对照。没有复制上游实现，也不宣称复刻整个库或兼容其示例文件格式。

**新增优化：**在自定义离线分片协议中实现跨块交织、坏片 CRC 转擦除、整文件 SHA-256 验收。使用 8 个数据片加 4 个校验片时，同一组连续丢 8 个发送位置的实验，整文件恢复由顺序发送的 **9/96** 变为四块交织的 **96/96**；校验数量和发送字节数不变。

[实验报告](evidence/report.html) · [设计与复刻边界](docs/DESIGN.md) · [Java 对拍证据](evidence/upstream.json) · [逐试验数据](evidence/trials.csv)

[![ShardRelay 验证报告](evidence/preview.webp)](evidence/report.html)

## 复跑

Python 3.10+，除 NumPy 无其他运行时依赖。Java 对拍可选，需要 JDK 17+ 和 Git。日常测试与合成丢包实验不需 Java。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m shardrelay.lab bench build/bench
python docs/report.py build/bench/summary.json build/bench/report.html
```

文件演示（Windows 下把 python 换成 py 即可）：

```sh
python -c "from pathlib import Path; Path('example.bin').write_bytes(bytes(range(256))*200)"
python -m shardrelay.lab pack example.bin demo4 --interleave 4
python -m shardrelay.lab drop-burst demo4/manifest.json demo4/capture.sr lost.sr --start 1 --count 8
python -m shardrelay.lab recover demo4/manifest.json lost.sr restored.bin
```

读写的是定长包记录模拟，不是 UDP，也不包含被动监听、发包服务器或机密性/认证。恢复失败返回 3，不留下伪造的恢复文件。
