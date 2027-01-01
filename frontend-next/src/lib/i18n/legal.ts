import type { Lang } from '@/lib/i18n/translations';

export type LegalDocumentId = 'disclaimer' | 'terms' | 'privacy';

type LegalSection = {
    id: string;
    title: string;
    paragraphs?: string[];
    bullets?: string[];
    important?: string;
};

export type LegalDocumentCopy = {
    eyebrow: string;
    title: string;
    accent: string;
    intro: string;
    updated: string;
    readingTime: string;
    summaryLabel: string;
    summary: string;
    toc: string;
    contact: string;
    nav: Record<LegalDocumentId, string>;
    sections: LegalSection[];
};

const commonVi = {
    eyebrow: 'PHÁP LÝ & MINH BẠCH',
    updated: 'Cập nhật lần cuối: 12 tháng 8, 2026',
    readingTime: 'Khoảng 6 phút đọc',
    summaryLabel: 'Tóm tắt nhanh',
    toc: 'Nội dung',
    contact: 'Cần trao đổi? Liên hệ quanganh.ibd@gmail.com.',
    nav: { disclaimer: 'Miễn trừ trách nhiệm', terms: 'Điều khoản', privacy: 'Quyền riêng tư' },
};

const commonEn = {
    eyebrow: 'LEGAL & TRANSPARENCY',
    updated: 'Last updated: August 12, 2026',
    readingTime: 'About 6 minutes',
    summaryLabel: 'Quick summary',
    toc: 'On this page',
    contact: 'Questions? Contact quanganh.ibd@gmail.com.',
    nav: { disclaimer: 'Disclaimer', terms: 'Terms', privacy: 'Privacy' },
};

const commonCn = {
    eyebrow: '法律与透明度',
    updated: '最后更新：2026 年 8 月 12 日',
    readingTime: '约 6 分钟',
    summaryLabel: '摘要',
    toc: '本页目录',
    contact: '有疑问？请联系 quanganh.ibd@gmail.com。',
    nav: { disclaimer: '免责声明', terms: '服务条款', privacy: '隐私政策' },
};

export const legalContent: Record<Lang, Record<LegalDocumentId, LegalDocumentCopy>> = {
    vi: {
        disclaimer: {
            ...commonVi,
            title: 'Tuyên bố', accent: 'miễn trừ trách nhiệm',
            intro: 'Các giới hạn quan trọng khi sử dụng dữ liệu thị trường, công cụ định giá và nội dung phân tích trên nền tảng.',
            summary: 'Nền tảng phục vụ mục đích thông tin và nghiên cứu, không phải khuyến nghị đầu tư. Dữ liệu và kết quả mô hình có thể sai, thiếu hoặc chậm; bạn phải tự kiểm chứng và tự chịu trách nhiệm với quyết định của mình.',
            sections: [
                { id: 'scope', title: '1. Phạm vi áp dụng', paragraphs: ['Tuyên bố này áp dụng cho stock.quanganh.org, các nguồn dữ liệu, biểu đồ, bộ lọc, mô hình định giá, nội dung AI và dịch vụ liên quan do Quang Anh cung cấp. Khi tiếp tục sử dụng nền tảng, bạn xác nhận đã đọc và chấp nhận các giới hạn dưới đây.'] },
                { id: 'not-advice', title: '2. Không phải tư vấn đầu tư', important: 'Không nội dung nào trên nền tảng là lời mời, khuyến nghị mua, bán hoặc nắm giữ chứng khoán.', paragraphs: ['Nền tảng không tạo quan hệ tư vấn, môi giới, ủy thác hay nghĩa vụ quản lý tài sản. Nội dung không xét đến tình hình tài chính, mục tiêu, thời hạn đầu tư hoặc khả năng chịu rủi ro riêng của bạn.', 'Bạn nên thực hiện thẩm định độc lập và tham khảo chuyên gia được cấp phép trước khi đưa ra quyết định tài chính quan trọng.'] },
                { id: 'data', title: '3. Dữ liệu và độ chính xác', paragraphs: ['Dữ liệu có thể đến từ sở giao dịch, đơn vị cung cấp bên thứ ba, tài liệu doanh nghiệp và quy trình tổng hợp tự động. Dù chúng tôi cố gắng kiểm tra chất lượng, dữ liệu có thể chậm, thiếu, trùng lặp hoặc sai do nguồn hay quá trình xử lý.'], bullets: ['Luôn đối chiếu với công bố chính thức của doanh nghiệp và sở giao dịch.', 'Dữ liệu thời gian thực có thể có độ trễ.', 'Giá, báo cáo và sự kiện quá khứ có thể được điều chỉnh sau khi công bố.'] },
                { id: 'models', title: '4. Mô hình định giá và nội dung AI', paragraphs: ['DCF, FCFE, FCFF, P/E, P/B, mô hình Graham, dự báo và phân tích AI phụ thuộc vào dữ liệu đầu vào và giả định. Kết quả là kịch bản tham khảo, không phải giá trị chắc chắn hay dự đoán hiệu suất tương lai.'], bullets: ['Thay đổi nhỏ về tăng trưởng, lãi suất chiết khấu hoặc biên lợi nhuận có thể làm kết quả thay đổi lớn.', 'Nội dung AI có thể thiếu ngữ cảnh hoặc diễn giải sai nguồn.', 'Người dùng cần đọc phương pháp, giả định và mức độ đầy đủ dữ liệu trước khi sử dụng kết quả.'] },
                { id: 'risk', title: '5. Rủi ro thị trường', important: 'Đầu tư chứng khoán có thể dẫn đến mất một phần hoặc toàn bộ vốn.', paragraphs: ['Hiệu suất trong quá khứ không bảo đảm kết quả tương lai. Giá và thanh khoản có thể biến động mạnh do thị trường, doanh nghiệp, chính sách, tỷ giá hoặc các sự kiện ngoài dự kiến.'] },
                { id: 'liability', title: '6. Giới hạn trách nhiệm', paragraphs: ['Trong phạm vi pháp luật cho phép, Quang Anh không chịu trách nhiệm đối với tổn thất phát sinh từ việc sử dụng hoặc không thể sử dụng nền tảng, dựa vào dữ liệu, gián đoạn dịch vụ, liên kết bên thứ ba hoặc quyết định đầu tư của người dùng. Không điều khoản nào loại trừ trách nhiệm không thể loại trừ theo pháp luật áp dụng.'] },
                { id: 'changes', title: '7. Thay đổi và liên hệ', paragraphs: ['Nội dung có thể được cập nhật khi dịch vụ, nguồn dữ liệu hoặc yêu cầu pháp lý thay đổi. Phiên bản đăng trên trang này là phiên bản hiện hành.'], important: commonVi.contact },
            ],
        },
        terms: {
            ...commonVi,
            title: 'Điều khoản', accent: 'sử dụng',
            intro: 'Quy tắc truy cập và sử dụng dữ liệu, công cụ nghiên cứu và nội dung trên nền tảng.',
            summary: 'Bạn có thể sử dụng nền tảng cho mục đích cá nhân và nghiên cứu hợp pháp. Không được khai thác dữ liệu tự động quy mô lớn, can thiệp hệ thống, sao chép hoặc phân phối lại nội dung khi chưa được chấp thuận.',
            sections: [
                { id: 'acceptance', title: '1. Chấp nhận điều khoản', paragraphs: ['Bằng việc truy cập hoặc sử dụng nền tảng, bạn đồng ý với Điều khoản này, Chính sách quyền riêng tư và Tuyên bố miễn trừ trách nhiệm. Nếu không đồng ý, bạn phải ngừng sử dụng dịch vụ.'] },
                { id: 'service', title: '2. Phạm vi dịch vụ', paragraphs: ['Dịch vụ bao gồm dữ liệu thị trường, báo cáo tài chính, tin tức, bộ lọc, mô hình định giá, xuất dữ liệu và các tính năng được bổ sung theo thời gian. Chúng tôi có thể thay đổi, tạm dừng hoặc ngừng một phần dịch vụ để bảo trì, bảo mật hoặc điều chỉnh sản phẩm.'] },
                { id: 'license', title: '3. Quyền sử dụng', paragraphs: ['Bạn được cấp quyền có giới hạn, không độc quyền, không chuyển nhượng để sử dụng nền tảng cho mục đích cá nhân, giáo dục, nghiên cứu và phi thương mại, phù hợp với pháp luật.'] },
                { id: 'prohibited', title: '4. Hành vi bị cấm', bullets: ['Thu thập tự động, crawl hoặc tải dữ liệu hàng loạt ngoài các chức năng được cung cấp.', 'Vượt qua giới hạn truy cập, kiểm soát bảo mật hoặc cố gắng truy cập trái phép.', 'Sao chép, bán, cấp phép lại hoặc phân phối lại dữ liệu và nội dung khi chưa có văn bản chấp thuận.', 'Dùng dịch vụ để thao túng thị trường, gian lận, phát tán mã độc hoặc xâm phạm quyền của người khác.', 'Mạo danh Quang Anh hoặc tạo ấn tượng rằng nội dung của bạn được nền tảng bảo chứng.'] },
                { id: 'data-ip', title: '5. Dữ liệu và sở hữu trí tuệ', paragraphs: ['Giao diện, mã nguồn, thiết kế, phương pháp trình bày và nội dung do Quang Anh tạo ra được bảo vệ theo pháp luật. Dữ liệu bên thứ ba vẫn thuộc quyền của nguồn tương ứng và có thể chịu điều kiện sử dụng riêng. Việc tải dữ liệu không chuyển giao quyền sở hữu cho người dùng.'] },
                { id: 'availability', title: '6. Tính sẵn sàng và bảo đảm', paragraphs: ['Dịch vụ được cung cấp trên cơ sở “như hiện có”. Chúng tôi không bảo đảm nền tảng luôn liên tục, không lỗi hoặc phù hợp với mọi mục đích. Giới hạn trách nhiệm và rủi ro đầu tư được quy định chi tiết tại Tuyên bố miễn trừ trách nhiệm.'] },
                { id: 'termination', title: '7. Tạm ngừng và chấm dứt', paragraphs: ['Chúng tôi có thể hạn chế hoặc chấm dứt quyền truy cập khi có dấu hiệu vi phạm điều khoản, gây rủi ro bảo mật, ảnh hưởng hệ thống hoặc theo yêu cầu pháp luật. Các nghĩa vụ về sở hữu trí tuệ, giới hạn trách nhiệm và giải quyết tranh chấp tiếp tục có hiệu lực sau khi chấm dứt.'] },
                { id: 'law', title: '8. Luật áp dụng, thay đổi và liên hệ', paragraphs: ['Điều khoản được điều chỉnh theo pháp luật Việt Nam. Chúng tôi có thể cập nhật điều khoản và sẽ công bố ngày hiệu lực trên trang này. Việc tiếp tục sử dụng sau khi cập nhật được xem là chấp nhận phiên bản mới.'], important: commonVi.contact },
            ],
        },
        privacy: {
            ...commonVi,
            title: 'Chính sách', accent: 'quyền riêng tư',
            intro: 'Cách nền tảng xử lý thông tin kỹ thuật, tùy chọn trình duyệt và yêu cầu liên quan đến dữ liệu cá nhân.',
            summary: 'Nền tảng lưu ngôn ngữ, giao diện và watchlist trên trình duyệt. Dữ liệu kỹ thuật tối thiểu có thể được xử lý để vận hành và bảo vệ dịch vụ. Thông tin bạn chủ động gửi chỉ được dùng để phản hồi và hỗ trợ.',
            sections: [
                { id: 'scope', title: '1. Phạm vi chính sách', paragraphs: ['Chính sách này áp dụng khi bạn truy cập stock.quanganh.org, sử dụng công cụ, tải dữ liệu hoặc liên hệ với chúng tôi. Chính sách không kiểm soát hoạt động của các trang hoặc nhà cung cấp dữ liệu bên thứ ba.'] },
                { id: 'collection', title: '2. Thông tin được xử lý', bullets: ['Tùy chọn lưu cục bộ như ngôn ngữ, giao diện sáng/tối và danh sách theo dõi.', 'Thông tin kỹ thuật cần thiết để truyền tải và bảo vệ dịch vụ, như địa chỉ IP, loại trình duyệt, thời gian truy cập, log lỗi và nội dung các tệp đã tải (giữ tối đa 12 tháng).', 'Nội dung bạn chủ động gửi qua email hoặc kênh hỗ trợ.', 'Thông tin tổng hợp hoặc ẩn danh về hiệu năng và cách tính năng được sử dụng.'] },
                { id: 'purpose', title: '3. Mục đích sử dụng', bullets: ['Cung cấp, duy trì và cải thiện nền tảng.', 'Ghi nhớ tùy chọn và cá nhân hóa trải nghiệm trên thiết bị.', 'Phát hiện lỗi, lạm dụng, tấn công và sự cố bảo mật.', 'Phản hồi yêu cầu hỗ trợ và thực hiện nghĩa vụ pháp lý.'] },
                { id: 'storage', title: '4. Lưu trữ trên trình duyệt', paragraphs: ['Ngôn ngữ, theme và watchlist hiện được lưu trong localStorage hoặc cookie trên thiết bị. Bạn có thể xóa chúng trong phần cài đặt trình duyệt. Việc xóa có thể đặt lại tùy chọn nhưng không ngăn bạn sử dụng các chức năng công khai.'] },
                { id: 'sharing', title: '5. Chia sẻ và nhà cung cấp dịch vụ', paragraphs: ['Chúng tôi không bán dữ liệu cá nhân. Thông tin có thể được xử lý bởi nhà cung cấp hạ tầng, hosting, bảo mật hoặc phân tích kỹ thuật trong phạm vi cần thiết để vận hành dịch vụ, hoặc được cung cấp khi pháp luật yêu cầu.'], bullets: ['Frontend được phân phối từ máy chủ của chúng tôi qua Cloudflare.', 'Backend và dữ liệu ứng dụng có thể được xử lý trên hạ tầng máy chủ của chúng tôi.', 'Liên kết hoặc nguồn dữ liệu bên thứ ba có chính sách riêng.'] },
                { id: 'security', title: '6. Bảo mật và thời hạn lưu giữ', paragraphs: ['Chúng tôi áp dụng biện pháp kỹ thuật và tổ chức hợp lý, nhưng không hệ thống truyền tải hoặc lưu trữ nào an toàn tuyệt đối. Dữ liệu được giữ trong thời gian cần thiết cho mục đích vận hành, bảo mật, hỗ trợ hoặc tuân thủ pháp luật rồi được xóa hoặc ẩn danh khi phù hợp.'] },
                { id: 'rights', title: '7. Quyền và lựa chọn của bạn', paragraphs: ['Tùy theo pháp luật áp dụng, bạn có thể yêu cầu truy cập, sửa, xóa, hạn chế hoặc phản đối việc xử lý dữ liệu cá nhân đã gửi cho chúng tôi. Chúng tôi có thể cần xác minh danh tính và giữ lại thông tin khi pháp luật hoặc yêu cầu bảo mật bắt buộc.'], bullets: ['Xóa localStorage/cookie trong trình duyệt để đặt lại tùy chọn.', 'Không gửi thông tin nhạy cảm không cần thiết qua email.', 'Liên hệ để thực hiện yêu cầu liên quan đến dữ liệu cá nhân.'] },
                { id: 'changes', title: '8. Trẻ em, thay đổi và liên hệ', paragraphs: ['Dịch vụ không hướng tới trẻ em và chúng tôi không chủ ý thu thập dữ liệu của trẻ em. Chính sách có thể được cập nhật khi sản phẩm hoặc pháp luật thay đổi; ngày cập nhật được ghi ở đầu trang.'], important: commonVi.contact },
            ],
        },
    },
    en: {
        disclaimer: {
            ...commonEn,
            title: 'Platform', accent: 'disclaimer',
            intro: 'Important limits when using market data, valuation tools, and analysis available through the platform.',
            summary: 'The platform is provided for information and research, not investment advice. Data and model outputs may be inaccurate, incomplete, or delayed; you must verify information and remain responsible for your decisions.',
            sections: [
                { id: 'scope', title: '1. Scope', paragraphs: ['This disclaimer applies to stock.quanganh.org and all related data feeds, charts, screeners, valuation models, AI content, and services provided by Quang Anh. By continuing to use the platform, you acknowledge and accept the limitations below.'] },
                { id: 'not-advice', title: '2. Not investment advice', important: 'Nothing on the platform is an offer or recommendation to buy, sell, or hold any security.', paragraphs: ['The platform does not create an advisory, brokerage, fiduciary, or asset-management relationship. Content does not account for your financial circumstances, objectives, investment horizon, or risk tolerance.', 'Conduct independent due diligence and consult a licensed professional before making a material financial decision.'] },
                { id: 'data', title: '3. Data and accuracy', paragraphs: ['Data may come from exchanges, third-party providers, company filings, and automated processing. Although we apply quality checks, information may be delayed, incomplete, duplicated, or incorrect because of source or processing issues.'], bullets: ['Verify information against official company and exchange disclosures.', 'Real-time feeds may be delayed.', 'Historical prices, reports, and events may be revised after publication.'] },
                { id: 'models', title: '4. Valuation models and AI content', paragraphs: ['DCF, FCFE, FCFF, P/E, P/B, Graham models, forecasts, and AI analysis depend on inputs and assumptions. Outputs are reference scenarios, not guaranteed values or predictions of future performance.'], bullets: ['Small changes in growth, discount rates, or margins may materially change an estimate.', 'AI content may omit context or misinterpret a source.', 'Review methodology, assumptions, and data completeness before relying on an output.'] },
                { id: 'risk', title: '5. Market risk', important: 'Investing in securities can result in the loss of some or all invested capital.', paragraphs: ['Past performance does not guarantee future results. Prices and liquidity may change rapidly due to market, company, policy, currency, or unexpected events.'] },
                { id: 'liability', title: '6. Limitation of liability', paragraphs: ['To the fullest extent permitted by law, Quang Anh is not liable for losses arising from use of or inability to use the platform, reliance on data, service interruption, third-party links, or user investment decisions. Nothing excludes liability that cannot lawfully be excluded.'] },
                { id: 'changes', title: '7. Changes and contact', paragraphs: ['This document may be updated as the service, data sources, or legal requirements change. The version published here is the current version.'], important: commonEn.contact },
            ],
        },
        terms: {
            ...commonEn,
            title: 'Terms of', accent: 'service',
            intro: 'Rules for accessing and using data, research tools, and content available through the platform.',
            summary: 'You may use the platform for lawful personal and research purposes. Large-scale automated extraction, system interference, copying, or redistribution without permission is prohibited.',
            sections: [
                { id: 'acceptance', title: '1. Acceptance', paragraphs: ['By accessing or using the platform, you agree to these Terms, the Privacy Policy, and the Disclaimer. If you do not agree, you must stop using the service.'] },
                { id: 'service', title: '2. Service scope', paragraphs: ['The service includes market data, financial statements, news, screening, valuation models, exports, and features added over time. We may modify, suspend, or discontinue portions of the service for maintenance, security, or product changes.'] },
                { id: 'license', title: '3. Permitted use', paragraphs: ['You receive a limited, non-exclusive, non-transferable right to use the platform for lawful personal, educational, research, and non-commercial purposes.'] },
                { id: 'prohibited', title: '4. Prohibited conduct', bullets: ['Automated scraping, crawling, or bulk extraction outside provided features.', 'Circumventing access limits or security controls, or attempting unauthorized access.', 'Copying, selling, sublicensing, or redistributing data or content without written permission.', 'Using the service for market manipulation, fraud, malware, or infringement of third-party rights.', 'Impersonating Quang Anh or implying that we endorse your content.'] },
                { id: 'data-ip', title: '5. Data and intellectual property', paragraphs: ['The interface, code, design, presentation methods, and original content are protected by law. Third-party data remains subject to its source rights and terms. Downloading data does not transfer ownership to you.'] },
                { id: 'availability', title: '6. Availability and warranties', paragraphs: ['The service is provided “as available.” We do not promise uninterrupted, error-free operation or fitness for every purpose. Investment risks and liability limitations are described in the Disclaimer.'] },
                { id: 'termination', title: '7. Suspension and termination', paragraphs: ['We may restrict or terminate access for suspected violations, security risks, system harm, or legal requirements. Intellectual-property, liability, and dispute provisions survive termination.'] },
                { id: 'law', title: '8. Governing law, changes, and contact', paragraphs: ['These Terms are governed by Vietnamese law. We may update them and will publish the effective date here. Continued use after an update constitutes acceptance of the revised Terms.'], important: commonEn.contact },
            ],
        },
        privacy: {
            ...commonEn,
            title: 'Privacy', accent: 'policy',
            intro: 'How the platform handles technical information, browser settings, and personal-data requests.',
            summary: 'The platform stores language, appearance, and watchlist preferences in your browser. Minimal technical data may be processed to operate and secure the service. Information you send voluntarily is used to respond and provide support.',
            sections: [
                { id: 'scope', title: '1. Scope', paragraphs: ['This policy applies when you visit stock.quanganh.org, use tools, download data, or contact us. It does not govern third-party sites or data providers.'] },
                { id: 'collection', title: '2. Information processed', bullets: ['Local preferences such as language, light/dark appearance, and watchlists.', 'Technical information needed to deliver and secure the service, such as IP address, browser type, access time, error logs, and which files were downloaded (kept for up to 12 months).', 'Information you voluntarily send by email or through support channels.', 'Aggregated or de-identified information about performance and feature usage.'] },
                { id: 'purpose', title: '3. How information is used', bullets: ['Provide, maintain, and improve the platform.', 'Remember settings and personalize the on-device experience.', 'Detect errors, abuse, attacks, and security incidents.', 'Respond to support requests and comply with legal obligations.'] },
                { id: 'storage', title: '4. Browser storage', paragraphs: ['Language, theme, and watchlist preferences are currently stored in localStorage or cookies on your device. You may clear them in browser settings. Clearing them resets preferences but does not prevent access to public features.'] },
                { id: 'sharing', title: '5. Service providers and disclosure', paragraphs: ['We do not sell personal data. Information may be processed by infrastructure, hosting, security, or technical analytics providers as necessary to operate the service, or disclosed where legally required.'], bullets: ['The frontend is delivered from our server through Cloudflare.', 'Application backend and data may be processed on our server infrastructure.', 'Third-party links and data sources have their own policies.'] },
                { id: 'security', title: '6. Security and retention', paragraphs: ['We use reasonable technical and organizational safeguards, but no transmission or storage system is completely secure. Information is retained as needed for operations, security, support, or legal compliance, then deleted or de-identified where appropriate.'] },
                { id: 'rights', title: '7. Your rights and choices', paragraphs: ['Depending on applicable law, you may request access, correction, deletion, restriction, or objection concerning personal data you submitted. We may verify identity and retain information where law or security requires.'], bullets: ['Clear localStorage or cookies to reset preferences.', 'Do not send unnecessary sensitive information by email.', 'Contact us to submit a personal-data request.'] },
                { id: 'changes', title: '8. Children, changes, and contact', paragraphs: ['The service is not directed to children and we do not knowingly collect children’s data. This policy may change as the product or law evolves; the update date appears at the top.'], important: commonEn.contact },
            ],
        },
    },
    cn: {
        disclaimer: {
            ...commonCn,
            title: '平台', accent: '免责声明',
            intro: '使用本平台的市场数据、估值工具和分析内容时的重要限制。',
            summary: '本平台仅供信息参考和研究之用，不构成投资建议。数据和模型结果可能不准确、不完整或存在延迟；您必须自行核实信息，并对自己的决定负责。',
            sections: [
                { id: 'scope', title: '1. 适用范围', paragraphs: ['本免责声明适用于 stock.quanganh.org 以及 Quang Anh 提供的所有相关数据、图表、选股器、估值模型、AI 内容和服务。继续使用本平台即表示您知悉并接受以下限制。'] },
                { id: 'not-advice', title: '2. 不构成投资建议', important: '本平台的任何内容均不构成买入、卖出或持有任何证券的要约或建议。', paragraphs: ['本平台不与您建立顾问、经纪、受托或资产管理关系。内容未考虑您的财务状况、投资目标、投资期限或风险承受能力。', '在作出重大财务决定之前，请进行独立的尽职调查，并咨询持牌专业人士。'] },
                { id: 'data', title: '3. 数据与准确性', paragraphs: ['数据可能来自交易所、第三方供应商、公司公告和自动化处理。尽管我们会进行质量检查，信息仍可能因来源或处理问题而延迟、不完整、重复或错误。'], bullets: ['请以公司和交易所的官方披露核实信息。', '实时数据可能存在延迟。', '历史价格、报告和事件在公布后可能被修订。'] },
                { id: 'models', title: '4. 估值模型与 AI 内容', paragraphs: ['DCF、FCFE、FCFF、P/E、P/B、格雷厄姆模型、预测和 AI 分析均取决于输入数据和假设。其结果是参考情景，并非保证价值，也不是对未来表现的预测。'], bullets: ['增长率、折现率或利润率的微小变化都可能显著改变估算结果。', 'AI 内容可能遗漏背景或误读来源。', '在依赖任何结果之前，请检查方法、假设和数据完整性。'] },
                { id: 'risk', title: '5. 市场风险', important: '投资证券可能导致部分或全部投资本金损失。', paragraphs: ['过往表现不保证未来结果。价格和流动性可能因市场、公司、政策、汇率或突发事件而迅速变化。'] },
                { id: 'liability', title: '6. 责任限制', paragraphs: ['在法律允许的最大范围内，对于因使用或无法使用本平台、依赖数据、服务中断、第三方链接或用户投资决定而造成的损失，Quang Anh 不承担责任。本条不排除依法不得排除的责任。'] },
                { id: 'changes', title: '7. 变更与联系方式', paragraphs: ['当服务、数据来源或法律要求发生变化时，本文件可能会更新。此处发布的版本为现行版本。'], important: commonCn.contact },
            ],
        },
        terms: {
            ...commonCn,
            title: '服务', accent: '条款',
            intro: '访问和使用本平台的数据、研究工具及内容的规则。',
            summary: '您可以出于合法的个人和研究目的使用本平台。未经许可，禁止大规模自动抓取、干扰系统、复制或再分发。',
            sections: [
                { id: 'acceptance', title: '1. 接受条款', paragraphs: ['访问或使用本平台即表示您同意本条款、隐私政策和免责声明。如不同意，您必须停止使用本服务。'] },
                { id: 'service', title: '2. 服务范围', paragraphs: ['本服务包括市场数据、财务报表、新闻、选股、估值模型、数据导出以及陆续增加的功能。我们可能因维护、安全或产品调整而修改、暂停或终止部分服务。'] },
                { id: 'license', title: '3. 允许的使用', paragraphs: ['您获得有限的、非独占的、不可转让的权利，可出于合法的个人、教育、研究和非商业目的使用本平台。'] },
                { id: 'prohibited', title: '4. 禁止行为', bullets: ['在平台提供的功能之外进行自动抓取、爬取或批量提取。', '绕过访问限制或安全控制，或试图未经授权访问。', '未经书面许可复制、出售、再许可或再分发数据或内容。', '利用本服务进行市场操纵、欺诈、传播恶意软件或侵犯第三方权利。', '冒充 Quang Anh，或暗示我们认可您的内容。'] },
                { id: 'data-ip', title: '5. 数据与知识产权', paragraphs: ['界面、代码、设计、呈现方式和原创内容受法律保护。第三方数据仍受其来源方的权利和条款约束。下载数据并不意味着所有权转移给您。'] },
                { id: 'availability', title: '6. 可用性与保证', paragraphs: ['本服务按“现有可用”状态提供。我们不承诺服务不中断、无错误或适合所有用途。投资风险和责任限制见免责声明。'] },
                { id: 'termination', title: '7. 暂停与终止', paragraphs: ['如怀疑存在违规、安全风险、系统损害或基于法律要求，我们可限制或终止访问。有关知识产权、责任和争议的条款在终止后继续有效。'] },
                { id: 'law', title: '8. 适用法律、变更与联系方式', paragraphs: ['本条款受越南法律管辖。我们可能更新本条款，并在此公布生效日期。更新后继续使用即表示接受修订后的条款。'], important: commonCn.contact },
            ],
        },
        privacy: {
            ...commonCn,
            title: '隐私', accent: '政策',
            intro: '本平台如何处理技术信息、浏览器设置和个人数据请求。',
            summary: '本平台将语言、外观和自选股偏好保存在您的浏览器中。为运行和保护服务，可能处理少量技术数据。您主动发送的信息仅用于回复和提供支持。',
            sections: [
                { id: 'scope', title: '1. 适用范围', paragraphs: ['本政策适用于您访问 stock.quanganh.org、使用工具、下载数据或与我们联系的情形，不适用于第三方网站或数据供应商。'] },
                { id: 'collection', title: '2. 处理的信息', bullets: ['本地偏好，如语言、浅色/深色外观和自选股。', '提供和保护服务所需的技术信息，如 IP 地址、浏览器类型、访问时间、错误日志以及下载过的文件（最长保留 12 个月）。', '您通过电子邮件或支持渠道主动发送的信息。', '关于性能和功能使用情况的汇总或去标识化信息。'] },
                { id: 'purpose', title: '3. 信息用途', bullets: ['提供、维护和改进本平台。', '记住设置，并在设备上提供个性化体验。', '发现错误、滥用、攻击和安全事件。', '回应支持请求并履行法律义务。'] },
                { id: 'storage', title: '4. 浏览器存储', paragraphs: ['语言、主题和自选股偏好目前保存在您设备的 localStorage 或 Cookie 中。您可以在浏览器设置中清除。清除后偏好将重置，但不影响访问公开功能。'] },
                { id: 'sharing', title: '5. 服务供应商与披露', paragraphs: ['我们不出售个人数据。为运行服务，信息可能由基础设施、托管、安全或技术分析供应商处理，或在法律要求时披露。'], bullets: ['前端由我们的服务器经 Cloudflare 提供。', '应用后端和数据可能在我们的服务器基础设施上处理。', '第三方链接和数据来源有其各自的政策。'] },
                { id: 'security', title: '6. 安全与保留', paragraphs: ['我们采取合理的技术和组织保护措施，但任何传输或存储系统都不是绝对安全的。信息在运营、安全、支持或法律合规所需的期限内保留，之后视情况删除或去标识化。'] },
                { id: 'rights', title: '7. 您的权利与选择', paragraphs: ['根据适用法律，您可以就所提交的个人数据请求访问、更正、删除、限制处理或提出异议。我们可能会核实身份，并在法律或安全需要时保留信息。'], bullets: ['清除 localStorage 或 Cookie 以重置偏好。', '请勿通过电子邮件发送不必要的敏感信息。', '如需提出个人数据请求，请与我们联系。'] },
                { id: 'changes', title: '8. 儿童、变更与联系方式', paragraphs: ['本服务并非面向儿童，我们也不会在知情的情况下收集儿童数据。本政策可能随产品或法律变化而调整；更新日期显示在页面顶部。'], important: commonCn.contact },
            ],
        },
    },
};
