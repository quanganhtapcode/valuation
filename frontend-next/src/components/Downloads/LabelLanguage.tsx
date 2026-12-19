type Props = {
    lang: 'vi' | 'en';
    value: string;
    onChange: (value: string) => void;
    format: string;
    market?: boolean;
};

export default function LabelLanguage({ lang, value, onChange, format, market }: Props) {
    const vi = lang === 'vi';
    const hint = format === 'csv'
        ? market
            ? (vi ? 'Nhãn được thêm cạnh mã cột trong hàng tiêu đề.' : 'Labels appear next to field codes in the header.')
            : (vi ? 'Nhãn nằm trong README.md của tệp ZIP. Mã cột CSV được giữ nguyên.' : 'Labels are in README.md inside the ZIP. CSV field codes stay unchanged.')
        : format === 'xlsx'
            ? (vi ? 'Xem nhãn trong bảng hoặc trang Field Dictionary.' : 'See labels in the worksheet or Field Dictionary.')
            : (vi ? 'Tên biến giữ nguyên khi đổi ngôn ngữ nhãn.' : 'Variable names stay the same in both languages.');
    return (
        <label className="block text-sm font-medium">
            {vi ? 'Ngôn ngữ nhãn biến' : 'Variable label language'}
            <select className="mt-2 block h-11 w-full rounded-lg border border-slate-300 bg-white px-3 dark:border-slate-700 dark:bg-slate-950"
                value={value} onChange={event => onChange(event.target.value)}>
                {market && format === 'csv' && <option value="">{vi ? 'Chỉ mã cột' : 'Field codes only'}</option>}
                <option value="vi">Tiếng Việt</option>
                <option value="en">English</option>
            </select>
            {value && <small className="mt-1 block text-slate-500">{hint}</small>}
        </label>
    );
}
