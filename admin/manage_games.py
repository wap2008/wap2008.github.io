import json
import os
import tempfile
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import messagebox, ttk
from urllib.parse import urlsplit

DATA_FILE = Path(__file__).resolve().parent.parent / 'data' / 'games.json'
CATEGORIES = {'WAP 页游': 'wap', 'H5 页游': 'h5-web', 'H5 游戏': 'h5-game', 'Flash 游戏': 'flash', '其他': 'other'}
LABELS = {value: key for key, value in CATEGORIES.items()}


def load_data():
    with DATA_FILE.open(encoding='utf-8') as file:
        data = json.load(file)
    data.setdefault('games', [])
    return data


def save_data(data):
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=DATA_FILE.parent, prefix='games-', suffix='.tmp')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.write(chr(10))
        os.replace(temporary, DATA_FILE)
    except Exception:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise


class Manager:
    def __init__(self, root):
        self.root = root
        self.data = load_data()
        self.selected = None
        root.title('游戏数据管理')
        root.geometry('1100x700')
        root.minsize(900, 560)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        bar = ttk.Frame(root, padding=10)
        bar.grid(row=0, column=0, sticky='ew')
        ttk.Button(bar, text='新增游戏', command=self.add).pack(side='left')
        ttk.Button(bar, text='删除游戏', command=self.delete).pack(side='left', padx=6)
        ttk.Button(bar, text='\u4fdd\u5b58\u6570\u636e', command=self.save).pack(side='left')
        ttk.Button(bar, text='打开游戏', command=self.open_game).pack(side='left', padx=6)
        self.status = tk.StringVar(value=str(DATA_FILE))
        ttk.Label(bar, textvariable=self.status).pack(side='right')
        panes = ttk.Panedwindow(root, orient='horizontal')
        panes.grid(row=1, column=0, sticky='nsew', padx=10, pady=(0, 10))
        left, right = ttk.Frame(panes, padding=5), ttk.Frame(panes, padding=10)
        panes.add(left, weight=3)
        panes.add(right, weight=2)
        left.columnconfigure(0, weight=1)
        left.rowconfigure(1, weight=1)
        self.query = tk.StringVar()
        entry = ttk.Entry(left, textvariable=self.query)
        entry.grid(row=0, column=0, sticky='ew', pady=(0, 8))
        entry.bind('<KeyRelease>', lambda _e: self.refresh())
        self.tree = ttk.Treeview(left, columns=('id', 'name', 'category'), show='headings')
        for col, heading, width in (('id', '编号', 75), ('name', '游戏名称', 240), ('category', '分类', 100)):
            self.tree.heading(col, text=heading)
            self.tree.column(col, width=width, stretch=col == 'name')
        scroll = ttk.Scrollbar(left, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.grid(row=1, column=0, sticky='nsew')
        scroll.grid(row=1, column=1, sticky='ns')
        self.tree.bind('<<TreeviewSelect>>', self.select)
        self.tree.bind('<Double-1>', lambda _event: self.open_game())
        right.columnconfigure(1, weight=1)
        ttk.Label(right, text='游戏详情', font=('', 12, 'bold')).grid(row=0, column=0, columnspan=2, sticky='w', pady=(0, 8))
        self.values = {key: tk.StringVar() for key in ('gameId', 'gameName', 'url')}
        for row, (key, label) in enumerate((('gameId', '游戏编号'), ('gameName', '游戏名称'), ('url', '游戏地址')), 1):
            ttk.Label(right, text=label).grid(row=row, column=0, sticky='w', padx=(0, 10), pady=5)
            ttk.Entry(right, textvariable=self.values[key]).grid(row=row, column=1, sticky='ew', pady=5)
        ttk.Label(right, text='游戏分类').grid(row=4, column=0, sticky='w', padx=(0, 10), pady=5)
        self.category = tk.StringVar(value='WAP 页游')
        ttk.Combobox(right, textvariable=self.category, values=list(CATEGORIES), state='readonly').grid(row=4, column=1, sticky='ew', pady=5)
        self.flags = {}
        flagbar = ttk.Frame(right)
        flagbar.grid(row=5, column=0, columnspan=2, sticky='w', pady=8)
        for key, label in (('isHot', '热门'), ('isStop', '已停服'), ('isClassic', '经典')):
            self.flags[key] = tk.BooleanVar()
            ttk.Checkbutton(flagbar, text=label, variable=self.flags[key]).pack(side='left', padx=(0, 10))
        ttk.Separator(right).grid(row=6, column=0, columnspan=2, sticky='ew', pady=8)
        ttk.Label(right, text='公告内容').grid(row=7, column=0, sticky='nw', padx=(0, 10), pady=5)
        self.notice = tk.Text(right, height=5, wrap='word')
        self.notice.grid(row=7, column=1, sticky='ew', pady=5)
        self.notice.insert('1.0', self.data.get('noticeText', ''))
        ttk.Label(right, text='QQ群').grid(row=8, column=0, sticky='w', padx=(0, 10), pady=5)
        self.qq = tk.StringVar(value=str(self.data.get('qqGroup', '')))
        ttk.Entry(right, textvariable=self.qq).grid(row=8, column=1, sticky='ew', pady=5)
        ttk.Label(right, text='保存写入 data/games.json；部署静态站点后线上生效。', wraplength=360).grid(row=9, column=0, columnspan=2, sticky='w', pady=14)
        self.refresh()

    def refresh(self, selected=None):
        self.tree.delete(*self.tree.get_children())
        needle = self.query.get().casefold()
        for i, game in enumerate(self.data['games']):
            searchable = ' '.join(str(game.get(k, '')) for k in ('gameId', 'gameName', 'url')).casefold()
            if needle and needle not in searchable:
                continue
            self.tree.insert('', 'end', iid=str(i), values=(game.get('gameId', ''), game.get('gameName', ''), LABELS.get(game.get('category', ''), '未分类')))
        if selected is not None and self.tree.exists(str(selected)):
            self.tree.selection_set(str(selected))
            self.tree.see(str(selected))
            self.load_form(selected)

    def select(self, _event=None):
        chosen = self.tree.selection()
        if not chosen:
            return
        index = int(chosen[0])
        previous = self.selected
        if previous is not None and previous != index and not self.apply():
            self.tree.selection_set(str(previous))
            self.tree.focus(str(previous))
            return
        self.load_form(index)

    def load_form(self, index):
        self.selected = index
        game = self.data['games'][index]
        for key, variable in self.values.items():
            variable.set(str(game.get(key, '')))
        self.category.set(LABELS.get(game.get('category', ''), 'WAP 页游'))
        for key, variable in self.flags.items():
            variable.set(game.get(key) == 1)

    def apply(self):
        if self.selected is None:
            return True
        fields = {key: variable.get().strip() for key, variable in self.values.items()}
        if not all(fields.values()):
            messagebox.showerror('资料不完整', '游戏编号、名称和地址不能为空。', parent=self.root)
            return False
        game = self.data['games'][self.selected]
        game.update(fields)
        game['category'] = CATEGORIES[self.category.get()]
        for key, variable in self.flags.items():
            if variable.get():
                game[key] = 1
            else:
                game.pop(key, None)
        return True

    def add(self):
        self.data['games'].append({'gameId': '', 'gameName': '', 'url': '', 'category': 'wap'})
        index = len(self.data['games']) - 1
        self.query.set('')
        self.refresh(index)
        self.status.set('填写新游戏后保存。')

    def open_game(self):
        url = self.values['url'].get().strip()
        parsed = urlsplit(url)
        if parsed.scheme not in ('http', 'https') or not parsed.netloc:
            messagebox.showerror('\u65e0\u6cd5\u6253\u5f00\u94fe\u63a5', '\u8bf7\u9009\u62e9\u6e38\u620f\uff0c\u5e76\u586b\u5199\u6709\u6548\u7684 http \u6216 https \u5730\u5740\u3002', parent=self.root)
            return
        try:
            opened = webbrowser.open(url, new=2)
        except Exception as error:
            messagebox.showerror('\u6253\u5f00\u5931\u8d25', str(error), parent=self.root)
            return
        if not opened:
            messagebox.showwarning('\u6d4f\u89c8\u5668\u672a\u54cd\u5e94', '\u672a\u80fd\u81ea\u52a8\u6253\u5f00\u6d4f\u89c8\u5668\uff0c\u8bf7\u68c0\u67e5\u672c\u673a\u9ed8\u8ba4\u6d4f\u89c8\u5668\u8bbe\u7f6e\u3002', parent=self.root)

    def delete(self):
        chosen = self.tree.selection()
        if not chosen:
            messagebox.showinfo('删除游戏', '请先选择游戏。', parent=self.root)
            return
        index = int(chosen[0])
        name = self.data['games'][index].get('gameName', '')
        if messagebox.askyesno('确认删除', '确定删除“' + name + '”吗？', parent=self.root):
            self.data['games'].pop(index)
            self.selected = None
            self.refresh()

    def save(self):
        if not self.apply():
            return
        self.data['noticeText'] = self.notice.get('1.0', 'end-1c')
        self.data['qqGroup'] = self.qq.get().strip()
        try:
            save_data(self.data)
        except (OSError, TypeError, ValueError) as error:
            messagebox.showerror('保存失败', str(error), parent=self.root)
            return
        self.refresh(self.selected)
        self.status.set('已保存 ' + str(len(self.data['games'])) + ' 条游戏记录')


def main():
    root = tk.Tk()
    try:
        Manager(root)
    except (OSError, json.JSONDecodeError) as error:
        messagebox.showerror('无法读取游戏数据', str(error), parent=root)
        root.destroy()
        return
    root.mainloop()


if __name__ == '__main__':
    main()
