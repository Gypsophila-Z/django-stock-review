from django import forms

from .models import ReviewNote


class ReviewNoteForm(forms.ModelForm):
    class Meta:
        model = ReviewNote
        fields = ['stock', 'title', 'content', 'trade_date', 'image', 'tags']
        labels = {
            'stock': '关联股票',
            'title': '复盘标题',
            'content': '复盘内容',
            'trade_date': '交易日期',
            'image': '复盘图片',
            'tags': '标签',
        }
        widgets = {
            'stock': forms.Select(attrs={'class': 'form-select'}),
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '请输入复盘标题'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'rows': 8, 'placeholder': '记录交易逻辑、风险与改进计划'}),
            'trade_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'image': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
            'tags': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '多个标签用逗号分隔'}),
        }
