import { common } from '@kit.AbilityKit';
import { fileIo as fs } from '@kit.CoreFileKit';
import { hilog } from '@kit.PerformanceAnalysisKit';
import { batteryInfo, thermal } from '@kit.BasicServicesKit';
import native from 'libentry.so';
import { BUILD, DBHASH, LENGTH, ROWS } from './Sql95Config';

@Entry
@Component
struct Index {
  @State status: string = 'V9.6 采集已就绪。请在电脑上启动复测。';
  @State used: boolean = false;
  @State plan: string = 'o2';

  aboutToAppear(): void {
    const token = AppStorage.get<string>('sq95Token') ?? '';
    if (token.length > 0) {
      this.plan = AppStorage.get<string>('sq95Plan') ?? '';
      setTimeout(() => { this.run(token); }, 450);
    }
  }

  private provision(context: common.UIAbilityContext, dst: string): void {
    if (fs.accessSync(dst) && fs.statSync(dst).size === LENGTH) {
      return;
    }
    const bytes = context.resourceManager.getRawFileContentSync('sql94/events.db');
    if (bytes.length !== LENGTH) {
      throw new Error('Rebuild entry: wrong packaged database length');
    }
    const f = fs.openSync(dst, fs.OpenMode.CREATE | fs.OpenMode.WRITE_ONLY | fs.OpenMode.TRUNC);
    try {
      if (fs.writeSync(f.fd, bytes.slice().buffer) !== LENGTH) {
        throw new Error('Short database write');
      }
    } finally {
      fs.closeSync(f);
    }
  }

  private sensors(): number[] {
    let t: number = -9999;
    let level: number = -1;
    let soc: number = -1;
    let charging: number = -1;
    try { t = batteryInfo.batteryTemperature; } catch (e) { t = -9999; }
    try { level = thermal.getLevel(); } catch (e) { level = -1; }
    try { soc = batteryInfo.batterySOC; } catch (e) { soc = -1; }
    try { charging = batteryInfo.chargingStatus; } catch (e) { charging = -1; }
    return [t, level, soc, charging];
  }

  private async run(token: string): Promise<void> {
    if (this.used) {
      return;
    }
    this.used = true;
    this.status = '正在运行 ' + this.plan.toUpperCase();
    try {
      const context = getContext(this) as common.UIAbilityContext;
      const data = context.filesDir + '/sql94_' + DBHASH + '.db';
      this.provision(context, data);
      const before: number[] = this.sensors();
      const v: number[] = await native.runBench(this.plan, data, context.cacheDir, BUILD);
      const after: number[] = this.sensors();
      const result: number[] = before.concat(after).concat(v);
      const total = (v[0] + v[1] + v[2] + v[3]) / 1000000;
      this.status = 'PASS   ' + this.plan.toUpperCase() + '   ' + total.toFixed(3) + ' ms' +
        '\n首行   ' + (v[0] / 1000000).toFixed(3) + ' ms' +
        '\n索引   ' + (v[1] / 1000000).toFixed(3) + ' ms' +
        '\n分组排序   ' + (v[2] / 1000000).toFixed(3) + ' ms' +
        '\n关联查询   ' + (v[3] / 1000000).toFixed(3) + ' ms' +
        '\n下一次测试需重启应用';
      hilog.info(0x0000, 'SqlBench96', 'SQL96_OK %{public}s %{public}s %{public}s %{public}s',
        token, BUILD, this.plan, JSON.stringify(result));
    } catch (err) {
      this.status = 'FAIL ' + String(err);
      hilog.error(0x0000, 'SqlBench96', 'SQL96_ERR %{public}s %{public}s', token, this.status);
    }
  }

  build() {
    Scroll() {
      Column({ space: 16 }) {
        Text('SQLite 3.50.4').fontSize(32).fontWeight(FontWeight.Bold)
        Text('HarmonyOS  /  ARM64  /  ' + ROWS.toString() + ' 行').fontSize(16)
        Text('Build ' + BUILD + '    V9.6  /  6 plans').fontSize(14)
        ForEach(['o2', 'o3', 'p15', 'p21', 'p23', 'p26'], (p: string) => {
          Button(p.toUpperCase()).width('100%').enabled(!this.used).onClick(() => {
            this.plan = p;
            this.run('manual');
          })
        })
        Text(this.status).fontSize(18).width('100%')
      }.width('100%').padding(24).alignItems(HorizontalAlign.Start)
    }.width('100%').height('100%')
  }
}
