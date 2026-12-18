##############################################################################
#
# Copyright (c) 2017 Vifib SARL and Contributors. All Rights Reserved.
#
# WARNING: This program as such is intended to be used by professional
# programmers who take the whole responsibility of assessing all potential
# consequences resulting from its eventual inadequacies and bugs
# End users who are looking for a ready-to-use solution with commercial
# guarantees and support are strongly adviced to contract a Free Software
# Service Company
#
# This program is Free Software; you can redistribute it and/or
# modify it under the terms of the GNU General Public License
# as published by the Free Software Foundation; either version 3
# of the License, or (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program; if not, write to the Free Software
# Foundation, Inc., 59 Temple Place - Suite 330, Boston, MA  02111-1307, USA.
#
##############################################################################

import unittest
import contextlib
import os
import shutil
import sqlite3
import tempfile
import time

import psutil

from ..promise import data
from slapos.monitor.collect import ResourceCollect

class TestMonitorCollect(unittest.TestCase):

  base_path, = data.__path__

  def setUp(self):
    self.status = "ok"
    self.tmp_dir = tempfile.mkdtemp()
    self.db_path = os.path.join(self.tmp_dir, 'collector.db')

    # populate db
    with open(self.base_path+"/monitor_collect.sql") as f:
      sql = f.read()
    with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
      conn.executescript(sql)

    # inititalise
    self.collector = ResourceCollect(self.db_path)

  def test_getPartitionUsedMemoryAverage(self):
    self.assertAlmostEqual(1195.492578125,
      self.collector.getPartitionUsedMemoryAverage('slapuser15', '2017-09-16'))

  def test_getPartitionCPULoadAverage(self):
    self.assertAlmostEqual(2.16,
      self.collector.getPartitionCPULoadAverage('slapuser15', '2017-09-16'))

  def test_getPartitionDiskUsedAverage(self):
    self.assertAlmostEqual(35.5234375,
      self.collector.getPartitionDiskUsedAverage('slapuser15', '2017-04-18'))

  def test_getPartitionConsumption(self):
    data = self.collector.getPartitionConsumption('slapuser15', date_scope='2017-09-16', 
                                             min_time='00:01:00', max_time='00:13:00')
    self.assertAlmostEqual(1302.66, data[0]['cpu_time'])
    self.assertAlmostEqual(26825304064.0, data[0]['io_rw_counter'])

  def test_getPartitionConsumption_with_zombie_process(self):
    pid = os.fork()
    if pid == 0:
      os._exit(0)
    try:
      deadline = time.time() + 120
      while psutil.Process(pid).status() != psutil.STATUS_ZOMBIE:
        if time.time() > deadline:
          self.fail("child process %s did not become a zombie" % pid)
        time.sleep(0.01)

      with contextlib.closing(sqlite3.connect(self.db_path)) as conn:
        conn.execute(
          'INSERT INTO "user" VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
          ('slapuser15', pid, '%s-zombie' % pid, 0.0, 0.0, 1.0,
           0.0, 0.0, 0.0, 0.0, '2017-09-16', '00:05:00', 1))
        conn.commit()

      with self.assertLogs(level='WARNING') as logs:
        data = self.collector.getPartitionConsumption(
          'slapuser15', date_scope='2017-09-16',
          min_time='00:01:00', max_time='00:13:00')

      zombie_entry, = [entry for entry in data if entry['pid'] == pid]
      self.assertIn('name', zombie_entry)
      self.assertIn('user', zombie_entry)
      self.assertIn('date', zombie_entry)
      self.assertEqual('[%s] <defunct>' % zombie_entry['name'],
                       zombie_entry['command'][0])
      self.assertIn(
        'zombie process found: pid=%s, name=%s' % (pid, zombie_entry['name']),
        '\n'.join(logs.output))
    finally:
      os.waitpid(pid, 0)

  def test_getPartitionComsumptionStatus(self):
    data = self.collector.getPartitionComsumptionStatus('slapuser15', date_scope='2017-09-16',
                                         min_time='00:01:00', max_time='00:13:00')
    self.assertAlmostEqual(7.3, data[0]['cpu_percent'])
    self.assertAlmostEqual(2822535483392.0, data[2]['io_rw_counter'])

  def tearDown(self):
    shutil.rmtree(self.tmp_dir)
if __name__ == '__main__':
  unittest.main()

