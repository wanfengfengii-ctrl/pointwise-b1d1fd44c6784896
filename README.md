# 窑温采集库

这是采集机内嵌的本地补正库。每个目录由一个库进程持有。库进程内可以交错调用补正、范围读点和整理。同一目录一次办理一个整理。Python 3.9 或更新版本即可运行。

```python
from kiln import Store
from kiln.inspection import review

with Store('shift-data') as kiln:
    kiln.begin('night')
    kiln.append('night', 7, b'\x0b\x00\x17\x00')
    kiln.confirm('night')
    with kiln.snapshot(7, 8) as point:
        print(list(point.rows()))
        print(list(review(point, 0, 20)))
    kiln.compact()
```

测点键是无符号 32 位整数。每条原样为至多 64 KiB 的偶数字节串，允许空原样。一批内测点各出现一次，后一批可以覆盖先前的测点。`begin` 开启以短 ASCII 名称标记的输入，`append` 每次接收一个测点，`confirm` 确认整批并返回确认序号，`cancel` 撤销尚未确认的输入。非法批号、未知收件、重复键、空批确认或非法原样抛出 `ValueError`。已确认的键没有删除入口。

`Store.snapshot(low, high)` 的区间左闭右开。`rows()` 按键序返回 `(key, raw_bytes)`，同一读点可从头再读，关闭后不能再读。`review(point, low, high)` 返回 `(key, 越限样点数)`，上下限均包含在合格区间内。空原样的越限数为零。`Store` 直接接收旧版数据目录。

事故夹具中的 x、y 为键 0、1。`Store(root, after_prefix=callback)` 可观察整理的真实文件写入，回调接收页号和已同步的前缀长度。事故夹具在回调中暂停一次整理，仍通过公开库入口办理另外的补正与读取。事故入口默认用小卷，`--full` 使用实长原样，`--case` 可选 `half-page`、`complete`、`resume`、`cancel`。满载资源观测从开库完成后、开启旧读点前开始，取消或确认及读点关闭后的整理均纳入同轮计量。文件计量根据目录及打开库文件的设备号和 inode 去重，包含已删未关闭的库文件。用 `.pointwise-runtime.json` 的参数数组启动演示和核验。演示在暂停整理时确认后续补正，分别实跑半页同步后与整理完成后强停，打印原目录重开的实读。核验在业务偏差时以非零退出。
