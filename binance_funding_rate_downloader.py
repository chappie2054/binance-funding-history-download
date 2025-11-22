#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
币安资金费率历史数据下载器 - 完整版
支持多线程批量下载，完全符合用户要求
"""

import requests
import json
import csv
import os
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional
import threading

class BinanceFundingRateDownloader:
    """币安资金费率下载器"""
    
    def __init__(self, max_workers: int = 15):
        self.max_workers = max_workers
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Content-Type': 'application/json'
        })
        
        # 统计信息
        self.stats = {
            'total': 0,
            'completed': 0,
            'failed': [],
            'start_time': None
        }
        self.lock = threading.Lock()
        
        # 输出目录
        self.output_dir = r'D:\temp\带时间间隔的历史资金费率数据'
        os.makedirs(self.output_dir, exist_ok=True)
        
    def get_all_symbols(self, include_all_status: bool = False) -> List[str]:
        """获取所有交易品种名称
        
        Args:
            include_all_status: 是否包含所有状态的品种（True=包含所有状态，False=仅TRADING状态）
        """
        status_filter = "所有状态" if include_all_status else "TRADING状态"
        print(f"正在获取{status_filter}的交易品种列表...")
        url = 'https://www.binance.com/fapi/v1/exchangeInfo'
        
        try:
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            symbols = []
            
            for symbol_info in data.get('symbols', []):
                symbol = symbol_info.get('symbol')
                if symbol:
                    if include_all_status:
                        # 包含所有状态的品种
                        symbols.append(symbol)
                    else:
                        # 仅TRADING状态的品种
                        if symbol_info.get('status') == 'TRADING':
                            symbols.append(symbol)
            
            print(f"成功获取到 {len(symbols)} 个{status_filter}交易品种")
            return symbols
            
        except Exception as e:
            print(f"获取交易品种列表失败: {e}")
            return []
    
    def get_funding_rate_history(self, symbol: str, page: int = 1, rows: int = 10000) -> Optional[Dict]:
        """获取指定品种的资金费率历史数据"""
        url = 'https://www.binance.com/bapi/futures/v1/public/future/common/get-funding-rate-history'
        
        payload = {
            "symbol": symbol,
            "page": page,
            "rows": rows
        }
        
        try:
            response = self.session.post(url, json=payload, timeout=30)
            response.raise_for_status()
            return response.json()
            
        except Exception as e:
            print(f"获取 {symbol} 资金费率数据失败: {e}")
            return None
    
    def process_data_item(self, item: Dict, symbol: str) -> Dict:
        """处理单个数据项"""
        calc_time = datetime.fromtimestamp(item.get('calcTime', 0) / 1000).strftime('%Y/%m/%d %H:%M')
        
        # 格式化资金费率
        try:
            rate_float = float(item.get('lastFundingRate', '0'))
            funding_rate = f"{rate_float * 100:.2f}%"
        except (ValueError, TypeError):
            funding_rate = "0.00%"
        
        return {
            '时间': calc_time,
            '合约': f"{item.get('symbol', symbol)} 永续",
            '资金费率间隔': f"{item.get('fundingIntervalHours', 8)}小时",
            '资金费率': funding_rate
        }
    
    def save_symbol_data(self, symbol: str, data: List[Dict]) -> bool:
        """保存单个品种的数据到CSV文件"""
        try:
            filename = f"{symbol.lower()}.csv"
            filepath = os.path.join(self.output_dir, filename)
            
            # 处理数据
            processed_data = [self.process_data_item(item, symbol) for item in data]
            
            # 写入CSV文件
            with open(filepath, 'w', newline='', encoding='gbk') as csvfile:
                fieldnames = ['时间', '合约', '资金费率间隔', '资金费率']
                writer = csv.DictWriter(csvfile, fieldnames=fieldnames, delimiter='\t')
                writer.writeheader()
                writer.writerows(processed_data)
            
            return True
            
        except Exception as e:
            print(f"保存 {symbol} 数据失败: {e}")
            return False
    
    def download_symbol(self, symbol: str) -> bool:
        """下载单个品种的完整数据"""
        try:
            all_data = []
            page = 1
            total_records = 0
            
            # 获取所有分页数据
            while True:
                result = self.get_funding_rate_history(symbol, page)
                
                if not result or result.get('code') != '000000':
                    error_msg = result.get('message', '未知错误') if result else '无响应'
                    print(f"获取 {symbol} 数据失败: {error_msg}")
                    return False
                
                data = result.get('data', [])
                total = result.get('total', 0)
                
                if not data:
                    break
                
                all_data.extend(data)
                total_records += len(data)
                
                # 检查是否已获取全部数据
                if total_records >= total:
                    break
                
                page += 1
                time.sleep(0.05)  # 短暂延迟避免请求过快
            
            # 保存数据
            if all_data:
                success = self.save_symbol_data(symbol, all_data)
                if success:
                    with self.lock:
                        self.stats['completed'] += 1
                    
                    progress = f"({self.stats['completed']}/{self.stats['total']})"
                    print(f"✓ {symbol}: 成功下载 {len(all_data)} 条记录 {progress}")
                    return True
                else:
                    with self.lock:
                        self.stats['failed'].append(symbol)
                    return False
            else:
                print(f"! {symbol}: 无数据可下载")
                return True
                
        except Exception as e:
            print(f"✗ {symbol}: 下载异常 - {e}")
            with self.lock:
                self.stats['failed'].append(symbol)
            return False
    
    def download_all(self, symbols: Optional[List[str]] = None, include_all_status: bool = False) -> None:
        """下载所有品种的数据
        
        Args:
            symbols: 指定要下载的品种列表，如果为None则自动获取所有品种
            include_all_status: 是否包含所有状态的品种（True=包含所有状态，False=仅TRADING状态）
        """
        # 获取品种列表
        if symbols is None:
            symbols = self.get_all_symbols(include_all_status=include_all_status)
        
        if not symbols:
            print("没有可下载的品种，程序退出")
            return
        
        # 初始化统计
        self.stats['total'] = len(symbols)
        self.stats['completed'] = 0
        self.stats['failed'] = []
        self.stats['start_time'] = time.time()
        
        status_info = "（包含所有状态）" if include_all_status else "（仅TRADING状态）"
        print(f"\n开始下载 {self.stats['total']} 个品种{status_info}的资金费率数据...")
        print(f"输出目录: {self.output_dir}")
        print(f"并发线程数: {self.max_workers}")
        print(f"开始时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        # 多线程下载
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(self.download_symbol, symbol): symbol 
                for symbol in symbols
            }
            
            for future in as_completed(futures):
                symbol = futures[future]
                try:
                    future.result()
                except Exception as e:
                    print(f"✗ {symbol}: 线程执行失败 - {e}")
                    with self.lock:
                        self.stats['failed'].append(symbol)
        
        # 打印最终统计
        self.print_final_stats()
    
    def print_final_stats(self):
        """打印最终统计信息"""
        duration = time.time() - self.stats['start_time']
        
        print(f"\n{'='*70}")
        print(f"下载完成统计")
        print(f"{'='*70}")
        print(f"总品种数: {self.stats['total']}")
        print(f"成功下载: {self.stats['completed']}")
        print(f"下载失败: {len(self.stats['failed'])}")
        print(f"总耗时: {duration:.2f} 秒")
        print(f"平均速度: {self.stats['total']/duration:.1f} 品种/秒")
        
        if self.stats['failed']:
            print(f"\n失败的品种 ({len(self.stats['failed'])} 个):")
            # 每行显示10个品种
            for i in range(0, len(self.stats['failed']), 10):
                batch = self.stats['failed'][i:i+10]
                print(f"  {', '.join(batch)}")
        
        print(f"\n文件保存位置: {self.output_dir}")
        print(f"{'='*70}")

def main():
    """主函数"""
    print("🚀 币安资金费率历史数据下载器")
    print("="*70)
    
    # 创建下载器
    downloader = BinanceFundingRateDownloader(max_workers=15)
    
    # 开始下载
    downloader.download_all()

if __name__ == "__main__":
    main()