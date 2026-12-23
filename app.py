import sys
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
import cv2
from PIL import Image, ImageTk
from counter import analyze, export

BG, FG, TEAL = '#f3f6f7', '#142c39', '#08776d'


class App:
    def __init__(self, root):
        self.root = root
        root.title('Fringe Counter   ·   亮条纹计数')
        root.configure(bg=BG)
        root.resizable(False, False)
        self.events = queue.Queue()
        self.path = self.result = None
        self.busy = False
        title = tk.Frame(root, bg=BG)
        title.pack(fill='x', padx=22, pady=16)
        tk.Label(title, text='亮条纹计数', font=('Microsoft YaHei', 18, 'bold'),
                 bg=BG, fg=FG).pack(side='left')
        self.choose = self.button(title, '选择视频', self.open)
        self.choose.pack(side='right')
        self.canvas = tk.Canvas(root, width=624, height=351, bg=FG, highlightthickness=0)
        self.canvas.pack(padx=22)
        self.canvas.create_text(312, 171, text='选择实验视频，预览首帧', fill='white', font=('Microsoft YaHei', 15))
        self.canvas.create_text(312, 207, text='视频只在本机处理', fill='#96cdc6')
        self.canvas.bind('<Button-1>', self.point)
        row = tk.Frame(root, bg=BG)
        row.pack(fill='x', padx=22, pady=10)
        tk.Label(row, text='点击十字交点选位    ·    顺时针转正角度 (°)', bg=BG, fg=FG).pack(side='left')
        self.angle = tk.Spinbox(row, from_=-90, to=90, width=6)
        self.angle.delete(0, 'end')
        self.angle.insert(0, '25')
        self.angle.pack(side='left', padx=6)
        self.go = self.button(row, '开始分析', self.run)
        self.go.pack(side='right')
        self.go.config(state='disabled')
        self.bar = ttk.Progressbar(root, length=624, maximum=100)
        self.bar.pack()
        bottom = tk.Frame(root, bg=BG)
        bottom.pack(fill='x', padx=22, pady=10)
        self.total = tk.Label(bottom, text='跟踪点  —      固定点  —', fg=TEAL, bg=BG, font=('Microsoft YaHei', 15, 'bold'))
        self.total.pack(side='left')
        self.save = self.button(bottom, '导出 CSV', self.download)
        self.save.pack(side='right')
        self.save.config(state='disabled')
        self.status = tk.Label(root, text='适合单向移动的近直条纹。无固定刻线时请参考固定点。', fg=FG,
                               bg=BG, wraplength=620, justify='left', anchor='nw', width=76, height=4)
        self.status.pack(fill='x', padx=22)
        root.after(120, self.poll)

    def button(self, row, title, fn):
        return tk.Button(row, text=title, command=fn, font=('Microsoft YaHei', 10, 'bold'),
                         relief='flat', bg=TEAL, fg='white', padx=17, pady=5, cursor='hand2')

    def open(self):
        path = filedialog.askopenfilename(filetypes=[('视频','*.mp4 *.mov *.avi *.mkv *.m4v'), ('所有文件','*.*')])
        if not path:
            return
        cap = cv2.VideoCapture(path)
        ok, f = cap.read()
        cap.release()
        if not ok:
            return messagebox.showerror('无法打开', '请检查文件格式，或转为 MP4 后重试。')
        self.path = path
        h, w = f.shape[:2]
        self.scale = min(624/w, 351/h)
        self.ox, self.oy = (624-w*self.scale)/2, (351-h*self.scale)/2
        self.center = round(w*666/1280), round(h*415/720)
        im = Image.fromarray(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
        self.photo = ImageTk.PhotoImage(im.resize((round(w*self.scale), round(h*self.scale))))
        self.go.config(state='normal')
        self.draw()

    def point(self, event):
        if self.busy or not self.path:
            return
        x, y = event.x-self.ox, event.y-self.oy
        if 0 <= x < self.photo.width() and 0 <= y < self.photo.height():
            self.center = round(x/self.scale), round(y/self.scale)
            self.draw()

    def draw(self):
        self.canvas.delete('all')
        self.canvas.create_image(312, 175.5, image=self.photo)
        x, y = self.center
        u, v = self.ox+x*self.scale, self.oy+y*self.scale
        self.canvas.create_oval(u-9,v-9,u+9,v+9,outline='#54fff2',width=2)
        self.save.config(state='disabled')
        self.total.config(text='跟踪点  —      固定点  —')
        self.bar['value'] = 0
        self.status.config(text=f'{Path(self.path).name}    ·    参考点 ({x}, {y})    ·    请核对圆环位置')

    def run(self):
        try:
            angle = float(self.angle.get())
            if not -90 <= angle <= 90:
                raise ValueError
        except ValueError:
            return messagebox.showerror('角度错误','请输入 -90 到 90 之间的数。')
        self.draw()
        self.busy = True
        for button in (self.choose, self.go, self.angle):
            button.config(state='disabled')
        self.status.config(text='正在读取视频…')
        def work():
            try:
                result = analyze(self.path, self.center, angle, lambda i,n: self.events.put((i,n)))
                self.events.put(result)
            except Exception as err:
                self.events.put(str(err))
        threading.Thread(target=work, daemon=True).start()

    def poll(self):
        while not self.events.empty():
            item = self.events.get()
            if isinstance(item, tuple):
                i,n = item
                self.bar['value'] = min(99, 100*i/max(1,n))
                self.status.config(text=f'正在分析第 {i} 帧')
                continue
            self.busy = False
            for button in (self.choose, self.go, self.angle):
                button.config(state='normal')
            if isinstance(item, str):
                self.status.config(text=item)
                continue
            self.result = item
            self.bar['value'] = 100
            self.total.config(text=f"跟踪点  {len(item['tracked'])} 条      固定点  {len(item['fixed'])} 条")
            self.save.config(state='normal')
            notes = [name+' · '+'，'.join(msg) for name,msg in item['notes'] if msg]
            self.status.config(text=f"{item['n']} 帧   ·   {item['fps']:.2f} fps   ·   {item['angle']:g}°   ·   结果可导出\n"+'\n'.join(notes))
        self.root.after(120, self.poll)

    def download(self):
        dest = filedialog.asksaveasfilename(defaultextension='.csv', initialfile=Path(self.path).stem+'_条纹.csv',
                                            filetypes=[('CSV 表格','*.csv')])
        if dest:
            try:
                if Path(dest).suffix.lower() != '.csv':
                    raise ValueError('请使用 .csv 扩展名。')
                export(self.result, dest)
                messagebox.showinfo('已导出',dest)
            except (OSError, ValueError) as err:
                messagebox.showerror('保存失败',str(err))


if __name__ == '__main__':
    root = tk.Tk()
    app = App(root)
    root.mainloop()

